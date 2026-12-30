"""ReplayInfo_*.bin: the client replay, with every player's position ~5 times a second.

Extracts a movement track for every player entity:

    parse_tracks(data) -> {entity_id: [(t, x, y, z), ...]}   # time-sorted

t is game time in seconds (same clock as the companion .json's Time /
TriggerPoint fields), x/y/z are metres in the same world frame as the .json
Position fields (y is height).

Layout (reverse-engineered 2026-09-28, checked against the .json kill and death
positions: median error under 0.5 m):

- The file is a chain of messages [0x00][f32 time][u8 flag][u16 type][u16 len][payload]
  (little-endian). time is game seconds, the same clock as the .json.
- Files from late December 2026 number message types 2000-2999 as 20000-20999 (2054 is
  now 20054). The payloads are unchanged and no file seen mixes the two, so
  ``iter_messages`` gives both back under the old numbers used here. Types below 2000
  (hits, Bolt Makers, Dinoculars) kept their numbers.
- Type 2054 holds positions: 0, zigzag(N), then N records of 19 unsigned LEB128
  varints (player index = low 24 bits of the entity id, then x, y, z as zigzag
  millimetres, then 15 fields not decoded), then 0 and a frame counter.
- Type 2055 holds player state: zigzag(N), then N records of 13 varints; the first
  is the full entity id (team slot in the top byte), which maps index -> entity id.
- Players are not in the feed while on the plane or while dead; lobby samples sit at
  y ~ 1400 m and are dropped.

It also extracts UAVs, Bolt Maker lightning zones and Dinoculars scans
(``parse_objects``). UAVs and Bolt Makers were checked
2026-09-29 against staff notes on a real match (a UAV into Deca Square at about 6:00,
Bolt Makers at 5:57 and 9:15) and the debugger log's lightning sounds:

- Type 2005 is one sample of a flying object, about every 0.2 s while it moves:
  object id, state, x, y, z (zigzag mm), frame, owner entity id (0 = none), kind,
  0, scan range in metres (a float: 65 for a player UAV, 100 for the general one),
  max health, health (it drops when the UAV is shot), spawn serial. Kind 1006 is a
  player's UAV (it starts above its owner and flies straight for about 20 s); kind 0
  is the general UAV (no owner, one per match, hovers and moves for several minutes,
  silent while hovering).
- Type 157 is a Bolt Maker lightning zone: centre x, z (zigzag mm), 20000 (not the
  zone's reach: strikes land up to ~80 m from the centre), 0, damage per strike (60),
  then per strike (x, z zigzag mm, strike radius mm, tick at 2000 a second), then team
  slot, 3 and the caster's entity id (its top byte is that team slot). That matches
  the OB51 patch notes: a 30 s zone, a random strike inside it every second, 60 damage.
- Type 847 is a Dinoculars scan (the Tactical Market item / Arvon's skill: it shows how
  many enemies are in a 50 m circle the player picks on the map, for 3 s): x, y (0),
  z (zigzag mm), scan radius as a float (50), a float clock, the scanner's entity id.
  Checked 2026-09-29 on the Day 11 replays: always 6 varints and 50 m, aimed 15-430 m
  away from the scanner, ~90 a match (a player can scan again after a cooldown).

Type 106 is one hit (checked 2026-10-15 on the Day 10 sample against the .json kills: the
killer is the attacker on the hits around each kill, and the weapon matches the kill's
weaponDataID): attacker entity, victim entity, damage, 0, zigzag weapon id, 0, 0, hit part.
A hit whose attacker is its victim is the zone, a fall or the player's own explosive; zone
ticks carry weapon -1 and 1-8 damage. Types 2010 and 168 repeat the same hits. Identical
106 messages at the same moment are separate pellets or splash hits and all count.

Standard library only. Never raises on bad or truncated data: it resyncs on the next
valid message and skips what it cannot decode.
"""

from __future__ import annotations

import struct

__all__ = [
    "parse_tracks",
    "parse_replay",
    "parse_objects",
    "iter_messages",
    "MSG_POSITIONS",
    "MSG_ENTITY_STATE",
    "parse_hits",
]

MSG_POSITIONS = 2054  # 0x0806: batch of per-player position records
MSG_ENTITY_STATE = 2055  # 0x0807: batch of per-player state, carries full ids
MSG_FLYING = 2005  # one sample of a flying object (UAVs)
MSG_THUNDER_AREA = 157  # a Bolt Maker lightning zone
MSG_DINOCULARS = 847  # a Dinoculars scan of a spot on the map
MSG_HIT = 106  # one hit: attacker, victim, damage, weapon

# Newer files: types 2000-2999 are written as 20000-20999
_MOVED_TYPES = range(20000, 21000)
_MOVED_BY = 18000

KIND_PLAYER_UAV = 1006
KIND_GENERAL_UAV = 0
_DRONE_KINDS = {KIND_PLAYER_UAV: "PLAYER_UAV", KIND_GENERAL_UAV: "GENERAL_UAV"}
BOLT_DURATION_S = 30.0  # OB51 patch notes: "a Lightning Zone that lasts for 30s"
SCAN_DURATION_S = 3.0  # Dinoculars shows the enemy count for 3 s
_DRONE_GAP = 150.0  # the general UAV goes quiet for ~60 s while it hovers

_HDR = struct.Struct("<fBHH")  # time, flag, msg type, payload length
_REC_LEN = 19  # varints per position record
_STATE_REC_LEN = 13  # varints per 2055 record
_LOBBY_MIN_Y = 1000.0  # pre-match lobby island sits at y ~= 1400 m
_MAX_T = 100000.0


def _read_varints(buf, limit=None):
    """Decode unsigned LEB128 varints from buf. Stops quietly at truncation."""
    out = []
    append = out.append
    n = len(buf)
    p = 0
    while p < n:
        b = buf[p]
        p += 1
        if b < 0x80:
            append(b)
        else:
            v = b & 0x7F
            s = 7
            while True:
                if p >= n:
                    return out  # truncated varint: drop it
                b = buf[p]
                p += 1
                v |= (b & 0x7F) << s
                if b < 0x80:
                    break
                s += 7
                if s > 70:
                    return out  # garbage
            append(v)
        if limit is not None and len(out) >= limit:
            break
    return out


def _zz(v):
    return (v >> 1) ^ -(v & 1)


def _header_ok(data, p, n, last_t):
    if p < 1 or p + 9 > n or data[p - 1] != 0:
        return None
    t, flag, mtype, ln = _HDR.unpack_from(data, p)
    if not (t == t) or t < 0.0 or t > _MAX_T:  # NaN / out of range
        return None
    if p + 9 + ln > n:
        return None
    if last_t is not None and (t + 5.0 < last_t or t > last_t + 300.0):
        return None
    return t, flag, mtype, ln


def _chained(data, p, n, last_t):
    """Header at p is valid and is followed by another valid header (or EOF)."""
    h = _header_ok(data, p, n, last_t)
    if h is None:
        return None
    nxt = p + 10 + h[3]
    if nxt + 9 > n:
        return h if nxt >= n else None
    if _header_ok(data, nxt, n, h[0]) is None:
        return None
    return h


def iter_messages(data):
    """Yield (offset, time, flag, type, payload) for every framed message.

    Layout: [0x00][f32 time][u8 flag][u16 type][u16 len][payload] repeated,
    starting at offset 0. On a framing error it resyncs by scanning forward
    for a header that chains into a second valid header. Types are always the old
    numbers, whichever version of the game wrote the file.
    """
    try:
        data = memoryview(data).tobytes() if not isinstance(data, bytes) else data
    except Exception:
        return
    n = len(data)
    p = 1
    last_t = None
    while p + 9 <= n:
        h = _chained(data, p, n, last_t)
        if h is None:
            p = _resync(data, p + 1, n, last_t)
            if p is None:
                return
            continue
        t, flag, mtype, ln = h
        if mtype in _MOVED_TYPES:
            mtype -= _MOVED_BY
        yield p, t, flag, mtype, data[p + 9 : p + 9 + ln]
        last_t = t if last_t is None else max(last_t, t)
        p += 10 + ln


def _resync(data, p, n, last_t, max_scan=4 * 1024 * 1024):
    end = min(n - 9, p + max_scan)
    while p < end:
        q = data.find(b"\x00", p - 1, end)
        if q < 0:
            return None
        p = q + 1
        if _chained(data, p, n, last_t) is not None:
            return p
        p += 1
    return None


def parse_replay(data, include_lobby=False):
    """Return a dict with 'tracks' (keyed by full entity id when known),
    'id_map' (low index -> full id), 'frames' (frame counter -> time) and
    'stats' (message counts, skipped records)."""
    raw = {}
    id_map = {}
    frames = {}
    stats = {"messages": 0, "pos_messages": 0, "records": 0, "bad_messages": 0, "bad_records": 0}
    try:
        for _off, t, _flag, mtype, pl in iter_messages(data):
            stats["messages"] += 1
            if mtype == MSG_POSITIONS:
                stats["pos_messages"] += 1
                _parse_positions(pl, t, raw, frames, stats)
            elif mtype == MSG_ENTITY_STATE:
                _parse_state_ids(pl, id_map)
    except Exception:  # never raise on bad data
        pass

    tracks = {}
    for low, pts in raw.items():
        if id_map and low not in id_map:
            stats["dropped_unknown_ids"] = stats.get("dropped_unknown_ids", 0) + 1
            continue
        if not include_lobby:
            pts = [r for r in pts if r[2] < _LOBBY_MIN_Y]
        if not pts:
            continue
        pts.sort(key=lambda r: r[0])
        # drop exact duplicate timestamps (keep last)
        dedup = []
        for r in pts:
            if dedup and dedup[-1][0] == r[0]:
                dedup[-1] = r
            else:
                dedup.append(r)
        key = id_map.get(low, low)
        tracks.setdefault(key, []).extend(dedup)
    return {"tracks": tracks, "id_map": id_map, "frames": frames, "stats": stats}


def parse_tracks(data, include_lobby=False):
    """Map entity_id -> time-sorted [(t, x, y, z)] in seconds / metres.

    entity_id is the full 32-bit player id used in the .json (team slot in
    the top byte, player index in the low 24 bits) when the replay's state
    messages reveal it, otherwise the bare player index.
    Pre-match lobby samples (y >= 1000 m) are dropped unless include_lobby.
    """
    try:
        return parse_replay(data, include_lobby)["tracks"]
    except Exception:
        return {}


def _parse_positions(pl, t, raw, frames, stats):
    try:
        tk = _read_varints(pl)
    except Exception:
        stats["bad_messages"] += 1
        return
    if len(tk) < 2:
        stats["bad_messages"] += 1
        return
    count = _zz(tk[1])
    avail = (len(tk) - 2) // _REC_LEN
    if count < 0 or count > avail or len(tk) != 4 + _REC_LEN * count:
        stats["bad_messages"] += 1  # misaligned: records unreliable
        return
    frames.setdefault(tk[-1], t)
    for i in range(count):
        b = 2 + _REC_LEN * i
        low = tk[b]
        x = _zz(tk[b + 1]) / 1000.0
        y = _zz(tk[b + 2]) / 1000.0
        z = _zz(tk[b + 3]) / 1000.0
        if (
            low <= 0
            or low > 0xFFFFFF
            or not (t == t)
            or abs(x) > 5000
            or abs(y) > 5000
            or abs(z) > 5000
        ):
            stats["bad_records"] += 1
            continue
        raw.setdefault(low, []).append((float(t), x, y, z))
        stats["records"] += 1


def _parse_state_ids(pl, id_map):
    try:
        tk = _read_varints(pl)
    except Exception:
        return
    if not tk:
        return
    count = _zz(tk[0])
    if count <= 0 or len(tk) != 1 + _STATE_REC_LEN * count:
        return
    for i in range(count):
        full = tk[1 + _STATE_REC_LEN * i]
        low = full & 0xFFFFFF
        if 0 < low and 0 < (full >> 24) < 256 and low not in id_map:
            id_map[low] = full


def parse_hits(data):
    """Every hit in the replay: ``[(t, attacker, victim, damage, weapon_id, part)]``.

    Entities are full ids (team slot in the top byte); ``weapon_id`` is the same number as
    kill weapons (-1 for the zone). Never raises."""
    hits = []
    try:
        for _off, t, _flag, mtype, pl in iter_messages(data):
            if mtype != MSG_HIT:
                continue
            v = _read_varints(pl)
            if len(v) != 8 or not (0 < v[0] < 1 << 32 and 0 < v[1] < 1 << 32) or v[2] > 10000:
                continue
            hits.append((float(t), v[0], v[1], v[2], _zz(v[4]), v[7]))
    except Exception:  # never raise on bad data
        pass
    return hits


def parse_objects(data):
    """UAVs, Bolt Maker lightning zones and Dinoculars scans in the replay.

    Returns ``{"drones": [...], "bolts": [...], "scans": [...]}``:

    - drone: kind ("PLAYER_UAV" or "GENERAL_UAV"), owner (entity id or None), range
      (scan radius, m), samples [(t, x, y, z)] in seconds / metres.
    - bolt: owner (caster entity id or None), t, duration (s), x, z, damage (per strike)
      and strikes [(t, x, z, radius)], one a second.
    - scan: owner (scanner entity id or None), t, duration (s), x, z, range (radius, m).
    """
    drones = []
    bolts = []
    scans = []
    open_drones = {}
    try:
        for _off, t, _flag, mtype, pl in iter_messages(data):
            if mtype == MSG_FLYING:
                _parse_drone(pl, t, open_drones, drones)
            elif mtype == MSG_THUNDER_AREA:
                bolt = _parse_bolt(pl, t)
                if bolt:
                    bolts.append(bolt)
            elif mtype == MSG_DINOCULARS:
                scan = _parse_scan(pl, t)
                if scan:
                    scans.append(scan)
    except Exception:  # never raise on bad data
        pass
    return {"drones": drones, "bolts": bolts, "scans": scans}


def _parse_scan(pl, t):
    v = _read_varints(pl)
    if len(v) != 6:
        return None
    return {
        "owner": v[5] or None,
        "t": t,
        "duration": SCAN_DURATION_S,
        "x": _zz(v[0]) / 1000.0,
        "z": _zz(v[2]) / 1000.0,
        "range": _float_bits(v[3]),
    }


def _parse_drone(pl, t, open_drones, drones):
    v = _read_varints(pl)
    if len(v) < 13 or v[7] not in _DRONE_KINDS:
        return
    key = (v[0], v[12])
    track = open_drones.get(key)
    if (
        track is None
        or track["kind"] != _DRONE_KINDS[v[7]]
        or t - track["samples"][-1][0] > _DRONE_GAP
    ):
        track = {
            "kind": _DRONE_KINDS[v[7]],
            "owner": v[6] or None,
            "range": _float_bits(v[9]),
            "samples": [],
        }
        open_drones[key] = track
        drones.append(track)
    track["samples"].append((t, _zz(v[2]) / 1000.0, _zz(v[3]) / 1000.0, _zz(v[4]) / 1000.0))


def _float_bits(v):
    """A float stored as the varint of its IEEE-754 bits; None if it isn't a sane one."""
    try:
        f = struct.unpack("<f", struct.pack("<I", v & 0xFFFFFFFF))[0]
    except struct.error:
        return None
    return round(f, 2) if 0 < f < 10000 else None


def _parse_bolt(pl, t):
    v = _read_varints(pl)
    if len(v) < 12 or (len(v) - 8) % 4:
        return None
    body = v[5:-3]
    first_tick = body[3]
    strikes = [
        (
            t + (body[i + 3] - first_tick) / 2000.0,
            _zz(body[i]) / 1000.0,
            _zz(body[i + 1]) / 1000.0,
            body[i + 2] / 1000.0,
        )
        for i in range(0, len(body), 4)
    ]
    return {
        "owner": v[-1] or None,
        "t": t,
        "duration": BOLT_DURATION_S,
        "damage": v[4],
        "x": _zz(v[0]) / 1000.0,
        "z": _zz(v[1]) / 1000.0,
        "strikes": strikes,
    }
