"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import { naira, percent, type PredictionPrize, type Road } from "@/lib/monthly";

type StaffT = {
  name: string;
  slug: string;
  stages: { id: number; name: string }[];
  registration: { current_stage: number };
};
type StageTop = {
  stage?: { id: number; name: string };
  qualify_count: number;
  table: {
    team: { id: number; name: string };
    group: string | null;
    group_rank: number;
    points: number;
    through: boolean;
  }[];
};

/** Staff > ₦1M Monthly: Roads (the 4-week race), the monthly tournament, seeding, groups and
 * sending teams on from each stage. */
export default function MonthlyManager() {
  const [roads, setRoads] = useState<Road[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(() => {
    api<Road[]>("/admin/monthly/roads")
      .then(setRoads)
      .catch((e) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function run(action: () => Promise<unknown>, done: string) {
    setError(null);
    setMsg(null);
    try {
      await action();
      setMsg(done);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "That didn't work.");
    }
  }

  return (
    <div className="mt-6 space-y-6">
      {error && <p className="text-sm text-bad">{error}</p>}
      {msg && <p className="text-sm text-ok">{msg}</p>}
      <NewRoad
        onSave={(body) =>
          run(
            () => api("/admin/monthly/roads", { method: "POST", body }),
            "Road made.",
          )
        }
      />
      <NewTournament
        roads={roads ?? []}
        onSave={(body) =>
          run(
            () => api("/admin/monthly/tournament", { method: "POST", body }),
            "Tournament made with its 3 stages and prizes.",
          )
        }
      />
      {(roads ?? []).map((r) => (
        <RoadCard key={r.slug} road={r} run={run} />
      ))}
      <PrizeAdmin />
    </div>
  );
}

function RoadCard({
  road,
  run,
}: {
  road: Road;
  run: (a: () => Promise<unknown>, done: string) => void;
}) {
  const [tournament, setTournament] = useState(road.tournament?.slug ?? "");
  const [pool, setPool] = useState(
    road.pool_fixed && road.pool ? String(road.pool) : "",
  );
  const [cap, setCap] = useState(road.pool_cap ? String(road.pool_cap) : "");
  const [win, setWin] = useState({
    posts_from: road.window?.from ?? "",
    posts_until: road.window?.until ?? "",
    counts_until: road.window?.counts_until ?? "",
  });
  return (
    <div className="card p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">{road.name}</h2>
      <p className="text-muted">
        {road.starts_on} to {road.ends_on} · seeds {road.seeds} · pool{" "}
        {road.pool_fixed
          ? naira(road.pool ?? 0)
          : `from reach (${naira(road.pool ?? 0)} so far)`}
        {road.seeded_at
          ? ` · seeded ${new Date(road.seeded_at).toLocaleString()}`
          : ""}
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <label className="block">
          <span className="text-xs font-semibold text-muted uppercase">
            Tournament it seeds (slug)
          </span>
          <input
            className="input mt-1"
            value={tournament}
            onChange={(e) => setTournament(e.target.value)}
          />
        </label>
        <label className="block">
          <span className="text-xs font-semibold text-muted uppercase">
            Fixed pool ₦ (empty = reach)
          </span>
          <input
            className="input mt-1"
            inputMode="numeric"
            value={pool}
            onChange={(e) => setPool(e.target.value)}
          />
        </label>
        <label className="block">
          <span className="text-xs font-semibold text-muted uppercase">
            Reach pool cap ₦ (both platforms)
          </span>
          <input
            className="input mt-1"
            inputMode="numeric"
            value={cap}
            onChange={(e) => setCap(e.target.value)}
          />
        </label>
        {(
          [
            ["posts_from", "First posting day"],
            ["posts_until", "Last posting day"],
            ["counts_until", "Numbers count until"],
          ] as const
        ).map(([key, label]) => (
          <label key={key} className="block">
            <span className="text-xs font-semibold text-muted uppercase">
              {label}
            </span>
            <input
              className="input mt-1"
              type="date"
              value={win[key]}
              onChange={(e) => setWin({ ...win, [key]: e.target.value })}
            />
          </label>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          className="btn btn-outline btn-sm"
          onClick={() =>
            run(
              () =>
                api(`/admin/monthly/roads/${road.slug}`, {
                  method: "PATCH",
                  body: {
                    tournament: tournament || null,
                    pool_naira: pool ? Number(pool) : null,
                    pool_cap: cap ? Number(cap) : null,
                    ...Object.fromEntries(
                      Object.entries(win).map(([k, v]) => [k, v || null]),
                    ),
                  },
                }),
              "Saved.",
            )
          }
        >
          Save
        </button>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          disabled={!road.tournament}
          onClick={() =>
            run(
              () =>
                api(`/admin/monthly/roads/${road.slug}/seed`, {
                  method: "POST",
                }),
              "Seeds invited into the semi-finals.",
            )
          }
        >
          {road.seeded_at ? "Seed again" : `Seed the top ${road.seeds}`}
        </button>
        {road.content_prize !== null && (
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() =>
              run(
                () =>
                  api(`/admin/monthly/roads/${road.slug}`, {
                    method: "PATCH",
                    body: { content_cash_paid: !road.content_cash_paid },
                  }),
                "Saved.",
              )
            }
          >
            Best content cash: {road.content_cash_paid ? "paid" : "not paid"}
          </button>
        )}
        <Link href="/monthly" className="btn btn-sm">
          Public page
        </Link>
      </div>
      {road.tournament && <StageTools slug={road.tournament.slug} run={run} />}
    </div>
  );
}

function StageTools({
  slug,
  run,
}: {
  slug: string;
  run: (a: () => Promise<unknown>, done: string) => void;
}) {
  const [t, setT] = useState<StaffT | null>(null);
  const [stage, setStage] = useState<number | null>(null);
  const [groups, setGroups] = useState("4");
  const [top, setTop] = useState<StageTop | null>(null);
  useEffect(() => {
    api<StaffT>(`/admin/tournaments/${slug}`)
      .then((d) => {
        setT(d);
        setStage((s) => s ?? d.registration.current_stage);
      })
      .catch(() => setT(null));
  }, [slug]);
  useEffect(() => {
    if (stage)
      api<StageTop>(`/admin/tournaments/${slug}/advance?stage=${stage}`)
        .then(setTop)
        .catch(() => setTop(null));
  }, [slug, stage]);
  if (!t) return null;
  const last = t.stages[t.stages.length - 1]?.id === stage;
  return (
    <div className="mt-4 border-t border-line pt-4">
      <p className="text-xs font-semibold text-muted uppercase">
        {t.name}: stages
      </p>
      <div className="mt-2 flex flex-wrap gap-2">
        {t.stages.map((s) => (
          <button
            key={s.id}
            type="button"
            className={`chip ${stage === s.id ? "chip-gold" : ""}`}
            onClick={() => setStage(s.id)}
          >
            {s.name}
            {s.id === t.registration.current_stage ? " · now" : ""}
          </button>
        ))}
      </div>
      {stage && (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="text-xs text-muted">Groups</span>
            <input
              className="input mt-1 w-20"
              inputMode="numeric"
              value={groups}
              onChange={(e) => setGroups(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() =>
              run(
                () =>
                  api(`/admin/tournaments/${slug}/groups`, {
                    method: "POST",
                    body: { stage, count: Number(groups) },
                  }),
                "Groups made.",
              )
            }
          >
            Make groups
          </button>
          {!last && (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() =>
                run(
                  () =>
                    api(`/admin/tournaments/${slug}/advance`, {
                      method: "POST",
                      body: { stage },
                    }),
                  "Sent to the next stage.",
                )
              }
            >
              Send the top {top?.qualify_count ?? ""}{" "}
              {top?.table.some((r) => r.group) ? "of each group" : ""} on
            </button>
          )}
        </div>
      )}
      {top && top.table.length > 0 && (
        <ul className="mt-3 grid gap-1 sm:grid-cols-2">
          {top.table.map((r) => (
            <li
              key={r.team.id}
              className={r.through ? "text-ok" : "text-muted"}
            >
              {r.group ? `${r.group} #${r.group_rank}` : `#${r.group_rank}`}{" "}
              {r.team.name} · {r.points} pts
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function NewRoad({ onSave }: { onSave: (body: object) => void }) {
  const [name, setName] = useState("");
  const [starts, setStarts] = useState("");
  return (
    <div className="card p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">New Road</h2>
      <p className="text-muted">
        4 weeks from a Monday. Its top 12 are the next tournament&apos;s seeds.
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <input
          className="input"
          placeholder="Road to February 2027"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <input
          className="input"
          type="date"
          value={starts}
          onChange={(e) => setStarts(e.target.value)}
        />
        <button
          type="button"
          className="btn btn-primary btn-sm"
          disabled={!name || !starts}
          onClick={() => onSave({ name, starts_on: starts })}
        >
          Make Road
        </button>
      </div>
    </div>
  );
}

function NewTournament({
  roads,
  onSave,
}: {
  roads: Road[];
  onSave: (body: object) => void;
}) {
  const [form, setForm] = useState({
    name: "",
    starts_on: "",
    pool: "1000000",
    keyword: "M1M",
    road: "",
  });
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm({ ...form, [k]: e.target.value });
  return (
    <div className="card p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">
        New monthly tournament
      </h2>
      <p className="text-muted">
        Makes Open qualifier (top 3 of each group go on) &gt; Semi-finals (top 6
        of each group) &gt; Grand final, 48 qualifier places, 10,000 DC entry,
        and the prize split of the pool. For January (invite only) leave the
        Road empty and add the 12 teams to the semi-finals in Staff &gt;
        Tournaments.
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <input
          className="input"
          placeholder="TDL Monthly February 2027"
          value={form.name}
          onChange={set("name")}
        />
        <input
          className="input"
          type="date"
          value={form.starts_on}
          onChange={set("starts_on")}
        />
        <input
          className="input"
          inputMode="numeric"
          placeholder="Pool ₦"
          value={form.pool}
          onChange={set("pool")}
        />
        <input
          className="input"
          placeholder="Room keyword"
          value={form.keyword}
          onChange={set("keyword")}
        />
        <select className="input" value={form.road} onChange={set("road")}>
          <option value="">No Road (invite only)</option>
          {roads.map((r) => (
            <option key={r.slug} value={r.slug}>
              {r.name}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          disabled={!form.name || !form.starts_on || !form.pool}
          onClick={() =>
            onSave({
              ...form,
              pool: Number(form.pool),
              road: form.road || undefined,
            })
          }
        >
          Make tournament
        </button>
      </div>
    </div>
  );
}

function PrizeAdmin() {
  const lastMonth = () => {
    const d = new Date();
    d.setUTCDate(1);
    d.setUTCMonth(d.getUTCMonth() - 1);
    return d.toISOString().slice(0, 7);
  };
  const [month, setMonth] = useState(lastMonth);
  const [data, setData] = useState<
    (PredictionPrize & { others: PredictionPrize["racing"] }) | null
  >(null);
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(() => {
    api<PredictionPrize & { others: PredictionPrize["racing"] }>(
      `/admin/monthly/prediction-prize?month=${month}`,
    )
      .then(setData)
      .catch((e) => setMsg(e.message));
  }, [month]);
  useEffect(load, [load]);
  async function act(body: object) {
    setMsg(null);
    try {
      await api("/admin/monthly/prediction-prize", {
        method: "POST",
        body: { month, ...body },
      });
      load();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "That didn't work.");
    }
  }
  return (
    <div className="card p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">Prediction prize</h2>
      <p className="text-muted">
        Best accuracy of the month, fans only, paid outside the site. Confirm
        once the month is over and the winner&apos;s name matches their bank
        account.
      </p>
      <div className="mt-3 flex flex-wrap items-end gap-2">
        <input
          className="input w-40"
          type="month"
          value={month}
          onChange={(e) => setMonth(e.target.value)}
        />
        <input
          className="input w-64"
          placeholder="Note (e.g. bank name checked)"
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </div>
      {msg && <p className="mt-2 text-bad">{msg}</p>}
      {data && (
        <>
          <p className="mt-3">
            {naira(data.prize.amount)} · winner:{" "}
            <b>{data.prize.winner ?? "not confirmed"}</b>
            {data.prize.paid_at ? " · paid" : ""}
          </p>
          <div className="mt-2 flex gap-2">
            {data.prize.winner && (
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() =>
                  act({ action: data.prize.paid_at ? "unpaid" : "paid" })
                }
              >
                {data.prize.paid_at ? "Mark not paid" : "Mark paid"}
              </button>
            )}
          </div>
          <ul className="mt-3 divide-y divide-line">
            {data.racing.map((r) => (
              <li key={r.user_id} className="flex items-center gap-3 py-1.5">
                <span className="w-6 text-muted">{r.rank}</span>
                <span className="flex-1">{r.name}</span>
                <span>{percent(r.accuracy)}</span>
                <span className="text-muted">
                  {r.picks} picks · {r.nights} nights
                </span>
                {!data.prize.paid_at && (
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() =>
                      act({ action: "confirm", user_id: r.user_id, note })
                    }
                  >
                    Confirm winner
                  </button>
                )}
              </li>
            ))}
          </ul>
          {data.racing.length === 0 && (
            <p className="mt-2 text-muted">
              Nobody is in the race for this month.
            </p>
          )}
        </>
      )}
    </div>
  );
}
