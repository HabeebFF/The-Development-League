"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import { naira, type Road } from "@/lib/monthly";

type StaffT = { name: string; slug: string; stages: { id: number; name: string }[]; registration: { current_stage: number } };
type StageTop = { stage?: { id: number; name: string }; qualify_count: number; table: { team: { id: number; name: string }; group: string | null; group_rank: number; points: number; through: boolean }[] };

/** Staff > ₦1M Monthly: Roads (the 4-week race), the monthly tournament, seeding, groups and
 * sending teams on from each stage. */
export default function MonthlyManager() {
  const [roads, setRoads] = useState<Road[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(() => {
    api<Road[]>("/admin/monthly/roads").then(setRoads).catch((e) => setError(e.message));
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
      <NewRoad onSave={(body) => run(() => api("/admin/monthly/roads", { method: "POST", body }), "Road made.")} />
      <NewTournament
        roads={roads ?? []}
        onSave={(body) => run(() => api("/admin/monthly/tournament", { method: "POST", body }), "Tournament made with its 3 stages and prizes.")}
      />
      {(roads ?? []).map((r) => (
        <RoadCard key={r.slug} road={r} run={run} />
      ))}
    </div>
  );
}

function RoadCard({ road, run }: { road: Road; run: (a: () => Promise<unknown>, done: string) => void }) {
  const [tournament, setTournament] = useState(road.tournament?.slug ?? "");
  const [pool, setPool] = useState(road.pool ? String(road.pool) : "");
  return (
    <div className="card p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">{road.name}</h2>
      <p className="text-muted">
        {road.starts_on} to {road.ends_on} · seeds {road.seeds} · pool {road.pool ? naira(road.pool) : "from reach"}
        {road.seeded_at ? ` · seeded ${new Date(road.seeded_at).toLocaleString()}` : ""}
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <label className="block">
          <span className="text-xs font-semibold text-muted uppercase">Tournament it seeds (slug)</span>
          <input className="input mt-1" value={tournament} onChange={(e) => setTournament(e.target.value)} />
        </label>
        <label className="block">
          <span className="text-xs font-semibold text-muted uppercase">Fixed pool ₦ (empty = reach)</span>
          <input className="input mt-1" inputMode="numeric" value={pool} onChange={(e) => setPool(e.target.value)} />
        </label>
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
                  body: { tournament: tournament || null, pool_naira: pool ? Number(pool) : null },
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
          onClick={() => run(() => api(`/admin/monthly/roads/${road.slug}/seed`, { method: "POST" }), "Seeds invited into the semi-finals.")}
        >
          {road.seeded_at ? "Seed again" : `Seed the top ${road.seeds}`}
        </button>
        {road.content_prize !== null && (
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() =>
              run(
                () => api(`/admin/monthly/roads/${road.slug}`, { method: "PATCH", body: { content_cash_paid: !road.content_cash_paid } }),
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

function StageTools({ slug, run }: { slug: string; run: (a: () => Promise<unknown>, done: string) => void }) {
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
    if (stage) api<StageTop>(`/admin/tournaments/${slug}/advance?stage=${stage}`).then(setTop).catch(() => setTop(null));
  }, [slug, stage]);
  if (!t) return null;
  const last = t.stages[t.stages.length - 1]?.id === stage;
  return (
    <div className="mt-4 border-t border-line pt-4">
      <p className="text-xs font-semibold text-muted uppercase">{t.name}: stages</p>
      <div className="mt-2 flex flex-wrap gap-2">
        {t.stages.map((s) => (
          <button key={s.id} type="button" className={`chip ${stage === s.id ? "chip-gold" : ""}`} onClick={() => setStage(s.id)}>
            {s.name}
            {s.id === t.registration.current_stage ? " · now" : ""}
          </button>
        ))}
      </div>
      {stage && (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="text-xs text-muted">Groups</span>
            <input className="input mt-1 w-20" inputMode="numeric" value={groups} onChange={(e) => setGroups(e.target.value)} />
          </label>
          <button
            type="button"
            className="btn btn-outline btn-sm"
            onClick={() => run(() => api(`/admin/tournaments/${slug}/groups`, { method: "POST", body: { stage, count: Number(groups) } }), "Groups made.")}
          >
            Make groups
          </button>
          {!last && (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => run(() => api(`/admin/tournaments/${slug}/advance`, { method: "POST", body: { stage } }), "Sent to the next stage.")}
            >
              Send the top {top?.qualify_count ?? ""} {top?.table.some((r) => r.group) ? "of each group" : ""} on
            </button>
          )}
        </div>
      )}
      {top && top.table.length > 0 && (
        <ul className="mt-3 grid gap-1 sm:grid-cols-2">
          {top.table.map((r) => (
            <li key={r.team.id} className={r.through ? "text-ok" : "text-muted"}>
              {r.group ? `${r.group} #${r.group_rank}` : `#${r.group_rank}`} {r.team.name} · {r.points} pts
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
      <p className="text-muted">4 weeks from a Monday. Its top 12 are the next tournament&apos;s seeds.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <input className="input" placeholder="Road to February 2027" value={name} onChange={(e) => setName(e.target.value)} />
        <input className="input" type="date" value={starts} onChange={(e) => setStarts(e.target.value)} />
        <button type="button" className="btn btn-primary btn-sm" disabled={!name || !starts} onClick={() => onSave({ name, starts_on: starts })}>
          Make Road
        </button>
      </div>
    </div>
  );
}

function NewTournament({ roads, onSave }: { roads: Road[]; onSave: (body: object) => void }) {
  const [form, setForm] = useState({ name: "", starts_on: "", pool: "1000000", keyword: "M1M", road: "" });
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  return (
    <div className="card p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">New monthly tournament</h2>
      <p className="text-muted">
        Makes Open qualifier (top 3 of each group go on) &gt; Semi-finals (top 6 of each group) &gt; Grand final, 48 qualifier places, 10,000
        DC entry, and the prize split of the pool. For January (invite only) leave the Road empty and add the 12 teams to the semi-finals in
        Staff &gt; Tournaments.
      </p>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <input className="input" placeholder="TDL Monthly February 2027" value={form.name} onChange={set("name")} />
        <input className="input" type="date" value={form.starts_on} onChange={set("starts_on")} />
        <input className="input" inputMode="numeric" placeholder="Pool ₦" value={form.pool} onChange={set("pool")} />
        <input className="input" placeholder="Room keyword" value={form.keyword} onChange={set("keyword")} />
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
          onClick={() => onSave({ ...form, pool: Number(form.pool), road: form.road || undefined })}
        >
          Make tournament
        </button>
      </div>
    </div>
  );
}
