"use client";

import Link from "next/link";

import DcBadge from "@/components/dc/DcBadge";
import type { Paged } from "@/lib/api";
import { BLANK_PHOTO } from "@/lib/cards";
import { useLivePerks } from "@/lib/dcBoard";
import {
  currentSeason,
  formBarHeight,
  mapName,
  ordinal,
  rows,
  shortDate,
  type RosterPlayer,
  type Season,
  type Standings,
  type TeamDetail,
  type TeamSummary,
} from "@/lib/league";
import { signed, type PPTable } from "@/lib/pp";
import { useApi } from "@/lib/useApi";

import Loading, { Skeleton } from "./Loading";
import RatingBadge from "./RatingBadge";
import { TeamMark } from "./TeamBadge";
import TeamTrophies from "./TeamTrophies";

function Tile({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-bg/60 px-3 py-3 sm:px-4 sm:py-4">
      <p className="font-display text-[34px] leading-none font-black tabular-nums sm:text-5xl">{value}</p>
      <p className="mt-1.5 font-mono text-[10px] tracking-[0.14em] text-muted uppercase">{label}</p>
    </div>
  );
}

const TH = "py-3 font-mono text-[11px] font-medium tracking-[0.14em] text-muted uppercase";

/** Placements in the last 12 maps as bars (desktop) or numbered squares (phone); a Booyah is gold. */
function RecentForm({ recent }: { recent: TeamSummary["recent"] }) {
  return (
    <section>
      <div className="hidden items-end justify-between sm:flex">
        <h2 className="section-title">Recent form</h2>
        <p className="font-mono text-[11px] tracking-[0.14em] text-muted uppercase">Placement · last {recent.length} maps</p>
      </div>
      <p className="kicker text-muted! sm:hidden">Recent form · last {recent.length} maps</p>

      <ol className="mt-6 hidden h-44 items-end gap-1.5 sm:flex">
        {recent.map((r, i) => (
          <li key={r.match} className="flex h-full max-w-16 flex-1 flex-col items-center justify-end">
            <Link href={`/matches/${r.match}`} className="flex h-full w-full flex-col justify-end" title={`${mapName(r.map)}: ${ordinal(r.placement)}, ${r.kills} kills`}>
              <span className="mb-1.5 text-center font-mono text-[11px] text-text-2">{r.placement}</span>
              <span className={`block w-full transition-opacity hover:opacity-80 ${r.placement === 1 ? "bg-accent" : "bg-panel-3"}`} style={{ height: `${formBarHeight(r.placement)}%` }} />
            </Link>
            <span className="mt-2 font-mono text-[10px] text-dim">M{i + 1}</span>
          </li>
        ))}
      </ol>

      <ol className="mt-3 grid grid-cols-10 gap-1 sm:hidden">
        {recent.slice(-10).map((r) => (
          <li key={r.match}>
            <Link
              href={`/matches/${r.match}`}
              className={`flex aspect-square items-center justify-center text-sm font-bold tabular-nums ${
                r.placement === 1 ? "bg-accent text-accent-ink" : r.placement <= 3 ? "bg-panel-2 text-text" : "bg-panel text-dim"
              }`}
              title={`${mapName(r.map)}: ${ordinal(r.placement)}`}
            >
              {r.placement}
            </Link>
          </li>
        ))}
      </ol>
      <p className="mt-1.5 flex justify-between text-xs text-muted sm:hidden">
        <span>Older</span>
        <span>Latest</span>
      </p>
    </section>
  );
}

function ByMap({ maps }: { maps: TeamSummary["by_map"] }) {
  return (
    <section>
      <h2 className="section-title">By map</h2>
      <table className="mt-4 w-full text-[15px]">
        <thead>
          <tr className="border-b border-line text-left">
            <th className={`${TH} pl-2.5`}>Map</th>
            <th className={`${TH} hidden text-right sm:table-cell`}>Played</th>
            <th className={`${TH} text-right`}>Avg place</th>
            <th className={`${TH} text-right`}>Booyah</th>
            <th className={`${TH} pr-2.5 text-right`}>K/M</th>
          </tr>
        </thead>
        <tbody>
          {maps.map((m) => (
            <tr key={m.map} className="border-b border-line">
              <td className="py-4 pl-2.5 font-semibold">{m.name}</td>
              <td className="hidden py-4 text-right text-text-2 tabular-nums sm:table-cell">{m.played}</td>
              <td className="py-4 text-right text-text-2 tabular-nums">{m.avg_placement.toFixed(1)}</td>
              <td className="py-4 text-right text-text-2 tabular-nums">{m.booyahs}</td>
              <td className="py-4 pr-2.5 text-right text-text-2 tabular-nums">{m.kills_per_match.toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function roleText(r: RosterPlayer): string {
  return [...new Set([r.role, r.card?.role_label].filter(Boolean).map((x) => x!.toUpperCase()))].join(" · ");
}

const kpm = (r: RosterPlayer) => (r.matches ? (r.kills / r.matches).toFixed(1) : "–");

/** One current player: photo, rating, role and their numbers for the team this season. */
function RosterCard({ r }: { r: RosterPlayer }) {
  const name = r.player.display_name || r.player.game_uid;
  const role = roleText(r);
  const body = (
    <>
      <span className="hatch relative block aspect-[243/220] overflow-hidden">
        {r.photo ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={r.photo} alt="" className="h-full w-full object-cover object-top" />
        ) : (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={BLANK_PHOTO} alt="" className="h-full w-full object-cover object-top opacity-30" />
        )}
        {r.avg_rating != null && (
          <span className="absolute top-3 left-3">
            <RatingBadge rating={r.avg_rating} />
          </span>
        )}
        {r.card && (
          <span className="absolute top-3 right-3 bg-bg/80 px-1.5 py-1 font-mono text-[11px] text-text-2" title={`Card rating ${r.card.overall}`}>
            {r.card.overall} OVR
          </span>
        )}
      </span>
      <span className="block p-3.5">
        <span className="flex items-center gap-2">
          <span className="min-w-0 flex-1 truncate font-display text-2xl leading-none font-extrabold uppercase">{name}</span>
          <DcBadge playerId={r.player.id} king={false} />
          {role && <span className={`tag ${/IGL/.test(role) ? "tag-gold" : "tag-outline"} shrink-0`}>{role}</span>}
        </span>
        <span className="mt-2 flex gap-4 text-sm text-muted">
          <span>
            <b className="font-bold text-text tabular-nums">{r.kills}</b> K
          </span>
          <span>
            <b className="font-bold text-text tabular-nums">{kpm(r)}</b> K/M
          </span>
          <span>
            <b className="font-bold text-text tabular-nums">{r.hs_pct == null ? "–" : `${r.hs_pct}%`}</b> HS
          </span>
        </span>
        <span className="mt-1.5 block truncate text-xs text-muted">
          {r.main_weapon ? <>Main weapon {r.main_weapon.name}</> : `${r.matches} played`}
          {!r.on_roster && " · from the logs"}
        </span>
      </span>
    </>
  );
  return (
    <li>
      {r.card ? (
        <Link href={`/cards/${r.player.id}`} className="card card-hover block h-full overflow-hidden">
          {body}
        </Link>
      ) : (
        <div className="card h-full overflow-hidden">{body}</div>
      )}
    </li>
  );
}

/** The phone roster: one line per player with the rating on the right. */
function RosterRow({ r }: { r: RosterPlayer }) {
  const name = r.player.display_name || r.player.game_uid;
  const role = roleText(r);
  const inner = (
    <>
      <span className="hatch h-12 w-12 shrink-0 overflow-hidden">
        {r.photo && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={r.photo} alt="" className="h-full w-full object-cover object-top" />
        )}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate font-semibold">{name}</span>
        <span className="block truncate text-[13px] text-muted">
          {role ? role.charAt(0) + role.slice(1).toLowerCase() : "Player"} · {r.kills} kills · HS {r.hs_pct == null ? "–" : `${r.hs_pct}%`}
        </span>
      </span>
      {/IGL/.test(role) && <span className="tag tag-gold">IGL</span>}
      {r.avg_rating != null && <RatingBadge rating={r.avg_rating} />}
    </>
  );
  return (
    <li className="border-b border-line">
      {r.card ? (
        <Link href={`/cards/${r.player.id}`} className="flex min-h-16 items-center gap-3 py-2">
          {inner}
        </Link>
      ) : (
        <div className="flex min-h-16 items-center gap-3 py-2">{inner}</div>
      )}
    </li>
  );
}

/** A team's page: header with this season's numbers, recent form, map record, roster and matches. */
export default function TeamView({ slug }: { slug: string }) {
  const enc = encodeURIComponent(slug);
  const live = useLivePerks();
  const team = useApi<TeamDetail>(`/teams/${enc}`);
  const seasons = useApi<Paged<Season>>("/seasons?page_size=100");
  const season = seasons.data ? currentSeason(rows(seasons.data)) : null;
  const sEnc = season ? encodeURIComponent(season.slug) : null;
  const table = useApi<Standings>(sEnc && `/seasons/${sEnc}/standings`);
  const summary = useApi<TeamSummary>(sEnc && `/teams/${enc}/summary?season=${sEnc}`);
  const ppTable = useApi<PPTable>("/pp");

  if (!team.data)
    return (
      <div className="mx-auto max-w-7xl px-4 py-8">
        {team.error ? <Loading error={team.error} /> : <Skeleton className="h-48" />}
      </div>
    );
  const t = team.data;
  const record = table.data?.rows.find((r) => r.team.id === t.id);
  const pp = ppTable.data?.rows.find((r) => r.team.id === t.id)?.pp;
  const recent = summary.data?.recent ?? [];
  const latest = recent.at(-1);
  const socials = Object.entries(t.socials ?? {}).filter(([, url]) => /^https?:\/\//.test(url));
  const banner = live?.banners[String(t.id)];
  const anchors = [
    ["Overview", "#overview"],
    ["Roster", "#roster"],
    ["Matches", "#matches"],
    ...(latest ? [["Rotations", `/matches/${latest.match}/rotations`]] : []),
    ["Cards", "/cards"],
  ];

  return (
    <>
      <section className="relative overflow-hidden border-b-2 border-accent bg-panel" id="overview">
        {banner && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={banner} alt="" className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-25" />
        )}
        <div className="relative mx-auto max-w-7xl px-4 pt-6 sm:pt-12">
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_520px] lg:items-end">
            <div className="min-w-0">
              <div className="flex items-center gap-4">
                <TeamMark team={t} size="xl" lead />
                <div className="min-w-0">
                  <p className="kicker">
                    {record ? `#${record.rank} overall` : "Team"}
                    {season ? ` · ${season.name}` : ""}
                  </p>
                  {(t.tag || socials.length > 0) && (
                    <p className="mt-1 flex flex-wrap gap-x-3 font-mono text-[11px] tracking-[0.14em] text-muted uppercase">
                      {t.tag && <span>{t.tag}</span>}
                      {socials.map(([name, url]) => (
                        <a key={name} href={url} target="_blank" rel="noreferrer" className="hover:text-accent">
                          {name}
                        </a>
                      ))}
                    </p>
                  )}
                </div>
              </div>
              <h1 className="mt-4 font-display text-[64px] leading-[0.86] font-black break-words uppercase sm:text-[120px] lg:text-[144px]">{t.name}</h1>
            </div>
            <div>
              {record ? (
                <div className="grid grid-cols-4 gap-px">
                  <Tile label="Points" value={record.total_points} />
                  <Tile label="Booyah" value={record.booyahs} />
                  <Tile label="Kills" value={record.kills} />
                  <Tile label="PP" value={pp === undefined ? "–" : signed(pp)} />
                </div>
              ) : table.loading ? (
                <Skeleton className="h-24" />
              ) : (
                <p className="text-sm text-muted">No matches this season yet.</p>
              )}
              <div className="mt-4 hidden items-center gap-4 sm:flex">
                <Link href="/account" className="btn btn-outline">
                  Request to join
                </Link>
                {latest && (
                  <Link href={`/matches/${latest.match}/rotations`} className="text-[15px] font-semibold text-accent hover:underline">
                    Rotations
                  </Link>
                )}
              </div>
            </div>
          </div>
          <nav className="mt-6 -mb-0.5 flex gap-6 overflow-x-auto sm:mt-10 sm:gap-8" aria-label={`${t.name} sections`}>
            {anchors.map(([label, href], i) => (
              <Link key={label} href={href} className={`tab shrink-0 ${i === 0 ? "border-accent! text-text!" : ""}`}>
                {label}
              </Link>
            ))}
          </nav>
        </div>
      </section>

      <div className="mx-auto max-w-7xl space-y-12 px-4 py-8 sm:py-12">
        {summary.data && (recent.length > 0 || summary.data.by_map.length > 0) ? (
          <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_520px]">
            {recent.length > 0 && <RecentForm recent={recent} />}
            {summary.data.by_map.length > 0 && (
              <div className="order-last lg:order-none">
                <ByMap maps={summary.data.by_map} />
              </div>
            )}
          </div>
        ) : summary.loading ? (
          <Skeleton className="h-56" />
        ) : null}

        <section id="roster" className="scroll-mt-24">
          <div className="flex items-end justify-between">
            <h2 className="section-title">Roster</h2>
            <Link href="/ratings" className="text-[15px] font-semibold text-accent hover:underline">
              <span className="hidden sm:inline">Player stats ›</span>
              <span className="sm:hidden">{t.roster.length} players ›</span>
            </Link>
          </div>
          {t.roster.length ? (
            <>
              <ul className="mt-5 hidden gap-4 sm:grid sm:grid-cols-3 lg:grid-cols-5">
                {t.roster.map((r) => (
                  <RosterCard key={r.player.id} r={r} />
                ))}
              </ul>
              <ul className="mt-3 border-t border-line sm:hidden">
                {t.roster.map((r) => (
                  <RosterRow key={r.player.id} r={r} />
                ))}
              </ul>
              <p className="mt-3 text-xs text-muted">
                Numbers are for {t.name} this season. K/M is kills per match; HS is headshot knocks out of knocks.
                {t.roster.some((r) => !r.on_roster) && " Players marked “from the logs” were seen playing for the team but staff haven’t added them to the roster yet."}
              </p>
            </>
          ) : (
            <p className="mt-3 text-sm text-muted">No roster yet.</p>
          )}
          {t.former.length > 0 && (
            <div className="mt-6">
              <h3 className="font-mono text-[11px] tracking-[0.14em] text-muted uppercase">Former players</h3>
              <ul className="mt-2 flex flex-wrap gap-2">
                {t.former.map((f) => (
                  <li key={f.player.id} className="tag tag-neutral normal-case">
                    {f.player.display_name || f.player.game_uid}
                    <span className="ml-1.5 text-muted">
                      {f.matches} match{f.matches === 1 ? "" : "es"}
                      {f.left_on ? ` · left ${shortDate(f.left_on)}` : ""}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        <TeamTrophies slug={t.slug} />

        <section id="matches" className="scroll-mt-24">
          <h2 className="section-title">Matches</h2>
          {recent.length ? (
            <ul className="mt-4 border-t border-line">
              {[...recent].reverse().map((r) => (
                <li key={r.match} className="border-b border-line">
                  <Link href={`/matches/${r.match}`} className="flex min-h-14 items-center gap-3 px-2.5 sm:gap-4 py-3 transition-colors hover:bg-panel">
                    <span className={`w-14 shrink-0 font-display text-2xl leading-none font-black ${r.placement === 1 ? "text-accent" : "text-dim"}`}>{ordinal(r.placement)}</span>
                    <span className="min-w-0 flex-1 truncate font-semibold">
                      {mapName(r.map)} <span className="font-normal text-muted">· Match {r.number}</span>
                    </span>
                    {r.placement === 1 && <span className="tag tag-gold hidden sm:inline-flex">Booyah</span>}
                    <span className="shrink-0 text-right text-sm text-muted tabular-nums">{r.kills} kills</span>
                    <span className="w-10 shrink-0 text-right font-bold tabular-nums">{r.points}</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : summary.loading ? (
            <div className="mt-4">
              <Loading count={5} />
            </div>
          ) : (
            <p className="mt-3 text-sm text-muted">No matches yet.</p>
          )}
        </section>

        <Link href="/account" className="btn btn-outline w-full sm:hidden">
          Request to join
        </Link>
      </div>
    </>
  );
}
