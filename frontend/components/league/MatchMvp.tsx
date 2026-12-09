"use client";

import Link from "next/link";

import { BLANK_PHOTO } from "@/lib/cards";
import type { MatchMvp as Mvp } from "@/lib/mvp";
import { useApi } from "@/lib/useApi";

import RatingBadge from "./RatingBadge";

function Num({ label, value }: { label: string; value: string | number }) {
  return (
    <span className="bg-panel-2 px-3 py-2.5">
      <span className="block text-lg leading-none font-bold tabular-nums">{value}</span>
      <span className="mt-1.5 block font-mono text-[9px] tracking-[0.1em] text-muted uppercase">{label}</span>
    </span>
  );
}

/** The match MVP: best match rating, their numbers, weapons and abilities seen in the replay. */
export default function MatchMvp({ id }: { id: number }) {
  const data = useApi<{ mvp: Mvp | null }>(`/matches/${id}/mvp`);
  const m = data.data?.mvp;
  if (!m) return null;
  return (
    <section className="card-rule relative bg-panel">
      <div className="p-5">
        <span className="tag tag-outline">Match MVP</span>
        <div className="mt-4 flex items-center gap-4">
          <span className="hatch relative h-[84px] w-[84px] shrink-0 overflow-hidden">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={m.photo || BLANK_PHOTO} alt="" className="h-full w-full object-cover object-top" />
          </span>
          <div className="min-w-0">
            <Link href={`/cards/${m.player_id}`} className="block truncate font-display text-[34px] leading-none font-black hover:text-accent">
              {m.name}
            </Link>
            <Link href={`/teams/${m.team.slug}`} className="mt-1 block text-[13px] text-muted hover:text-accent">
              {m.team.name}
            </Link>
            {m.rating != null && (
              <span className="mt-2 inline-block">
                <RatingBadge rating={m.rating} size="sm" />
              </span>
            )}
          </div>
        </div>
        <div className="mt-4 grid grid-cols-4 gap-0.5">
          <Num label="Kills" value={m.kills} />
          <Num label="Knocks" value={m.knocks ?? "–"} />
          <Num label="Dmg" value={m.damage == null ? "–" : m.damage.toLocaleString()} />
          <Num label="HS%" value={m.hs_pct == null ? "–" : m.hs_pct} />
        </div>
      </div>
      <div className="relative grid gap-4 border-t border-line-soft p-5">
        <div>
          <p className="label">Weapons used</p>
          {m.weapons.length ? (
            <ul className="mt-2 flex flex-wrap gap-2">
              {m.weapons.map((w) => (
                <li key={w.id} className="tag tag-neutral">
                  <span className="text-text">{w.name}</span>
                  <span className="ml-1.5 text-muted">
                    {w.kills}K · {w.knocks}N
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-muted">No named weapons in this match.</p>
          )}
        </div>
        <div>
          <p className="label">Skills seen in the replay</p>
          {m.skills.length ? (
            <ul className="mt-2 flex flex-wrap gap-2">
              {m.skills.map((s) => (
                <li key={s.kind} className="tag tag-neutral">
                  <span className="text-text">{s.label}</span>
                  {s.count > 1 && <span className="ml-1.5 text-muted">×{s.count}</span>}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-muted">None seen.</p>
          )}
        </div>
      </div>
      <p className="relative px-5 pb-4 text-xs text-muted">
        MVP is the best match rating. K = kills, N = knocks. The logs don&apos;t list equipped character skills; only Bolt Maker,
        Dinoculars and UAVs show up in the replay file.
      </p>
    </section>
  );
}
