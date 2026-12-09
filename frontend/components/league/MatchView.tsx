"use client";

import Link from "next/link";
import { Fragment, useState } from "react";

import type { KillList } from "@/lib/kills";
import type { MatchRatings as Ratings } from "@/lib/ratings";
import { canWatchMatch } from "@/lib/watch";
import type { MatchDay } from "@/lib/api";
import { dayName, mapName, plural, shortDate, type MatchDetail } from "@/lib/league";
import { clock } from "@/lib/replay";
import { useApi } from "@/lib/useApi";

import { useAuth } from "../Auth";

import KillTable from "./KillTable";
import Loading from "./Loading";
import MatchMvp from "./MatchMvp";
import MatchRatings from "./MatchRatings";
import { TeamMark } from "./TeamBadge";
import { rowKey } from "@/lib/a11y";

/** One match (Figma "Match detail"): the Booyah team, headline numbers, the scoreboard (tap a team
 * for its players), the MVP, top-rated players and the kill list. */
export default function MatchView({ id }: { id: number }) {
  const match = useApi<MatchDetail>(`/matches/${id}`);
  const kills = useApi<KillList>(`/kills?match=${id}`);
  const ratings = useApi<Ratings>(`/ratings?match=${id}`);
  const day = useApi<MatchDay>(match.data ? `/match-days/${match.data.match_day}` : null);
  const [open, setOpen] = useState<Set<number>>(new Set());
  const me = useAuth().me;
  if (!match.data)
    return (
      <div className="mx-auto max-w-7xl px-4 py-8">
        <Loading error={match.error} count={10} />
      </div>
    );
  const m = match.data;
  // Replays and rotations are for the teams that played this match (SCRIM-VIEWING).
  const canWatch = canWatchMatch(me, m.results.map((r) => r.team.id));

  function toggle(teamId: number) {
    setOpen((current) => {
      const next = new Set(current);
      if (next.has(teamId)) next.delete(teamId);
      else next.add(teamId);
      return next;
    });
  }

  const ordered = [...m.results].sort((a, b) => a.placement - b.placement);
  const winner = ordered[0] ?? null;
  const lobbyKills = m.results.reduce((n, r) => n + r.kills, 0);
  const dayLabel = day.data ? dayName(day.data) : "Match day";
  const tiles: [string, string | number][] = winner
    ? [
        ["Kills", winner.kills],
        ["Total points", winner.total_points],
        ["Teams", m.results.length],
        ["Lobby kills", lobbyKills],
      ]
    : [];

  return (
    <>
      <div className="mx-auto max-w-7xl px-4 pt-6 sm:pt-10">
        <nav aria-label="Breadcrumb" className="text-[13px] text-muted">
          <Link href="/results" className="hover:text-accent">
            Results
          </Link>{" "}
          /{" "}
          <Link href={`/results/${m.match_day}`} className="hover:text-accent">
            {dayLabel}
          </Link>{" "}
          / <span className="text-text">Match {m.number}</span>
        </nav>
        <div className="mt-8 flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
          <div className="min-w-0">
            <p className="kicker">
              <span className="text-accent">{mapName(m.map)}</span>
              <span className="text-muted">
                {" · "}
                {[dayLabel, `Match ${m.number}`, m.duration_s ? clock(m.duration_s) : null, shortDate(m.started_at)].filter(Boolean).join(" · ")}
              </span>
            </p>
            <p className="mt-3 flex gap-1.5">
              {winner && <span className="tag tag-gold">Booyah</span>}
              <span className="tag">Final</span>
            </p>
            <h1 className="mt-3 font-display text-[60px] leading-[0.88] font-black break-words sm:text-[120px]">{winner ? winner.team.name : `Match ${m.number}`}</h1>
            <div className="mt-6 flex flex-wrap gap-2.5">
              {m.vod_url && (
                <a href={m.vod_url} target="_blank" rel="noreferrer" className="btn btn-primary">
                  Watch the match
                </a>
              )}
              <Link href={`/matches/${m.id}/replay`} className={`btn ${m.vod_url ? "btn-outline" : "btn-primary"}`}>
                {canWatch ? "Watch replay" : "🔒 Replay · teams that played"}
              </Link>
              <Link href={`/matches/${m.id}/rotations`} className="btn btn-outline">
                {canWatch ? "Open rotations" : "🔒 Rotations · teams that played"}
              </Link>
            </div>
          </div>
          {tiles.length > 0 && (
            <dl className="grid shrink-0 grid-cols-2 gap-0.5 lg:w-[520px]">
              {tiles.map(([label, value]) => (
                <div key={label} className="bg-panel px-4 py-4 sm:px-5 sm:py-6">
                  <dt className="kicker text-muted">{label}</dt>
                  <dd className="mt-2 font-display text-[40px] leading-none font-black tabular-nums sm:text-[52px]">{value}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      </div>

      <div className="mx-auto grid max-w-7xl gap-12 px-4 py-12 lg:grid-cols-[minmax(0,1fr)_412px] lg:gap-6">
        <section className="min-w-0">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <h2 className="section-title">Scoreboard</h2>
            <p className="kicker text-muted">Tap a team for its players</p>
          </div>
          <div className="-mx-4 mt-4 overflow-x-auto px-4 sm:mx-0 sm:px-0">
          <table className="table">
            <thead>
              <tr>
                <th className="w-12 text-left">#</th>
                <th className="text-left">Team</th>
                <th className="text-right">Kills</th>
                <th className="hidden text-right sm:table-cell">Place pts</th>
                <th className="hidden text-right sm:table-cell">Kill pts</th>
                <th className="text-right text-text">Total</th>
              </tr>
            </thead>
            <tbody>
              {ordered.map((r) => (
                <Fragment key={r.team.id}>
                  <tr className="cursor-pointer" tabIndex={0} onClick={() => toggle(r.team.id)} onKeyDown={(e) => rowKey(e, () => toggle(r.team.id))} aria-expanded={open.has(r.team.id)}>
                    <td>
                      <span className={`font-display text-[28px] leading-none font-black ${r.placement === 1 ? "text-accent" : ""}`}>
                        {String(r.placement).padStart(2, "0")}
                      </span>
                    </td>
                    <td className="max-w-[11rem] sm:max-w-none">
                      <span className="flex min-w-0 items-center gap-3">
                        <TeamMark team={r.team} lead={r.placement === 1} />
                        <span className="truncate text-[15px] font-semibold">{r.team.name}</span>
                        {r.booyah && <span className="tag tag-gold hidden sm:inline-flex">Booyah</span>}
                      </span>
                    </td>
                    <td className="text-right text-muted">{r.kills}</td>
                    <td className="hidden text-right text-muted sm:table-cell">{r.placement_points}</td>
                    <td className="hidden text-right text-muted sm:table-cell">{r.kill_points}</td>
                    <td className="text-right text-[17px] font-bold">{r.total_points}</td>
                  </tr>
                  {open.has(r.team.id) && (
                    <tr className="bg-panel">
                      <td />
                      <td colSpan={5} className="py-3">
                        <ul className="space-y-1.5">
                          {r.players.map((p) => (
                            <li key={p.game_uid} className="flex items-center gap-3 text-[13px]">
                              <span className="flex min-w-0 flex-1 items-center gap-2 truncate">
                                {p.display_name}
                                {p.is_mvp && <span className="tag tag-outline">MVP</span>}
                              </span>
                              <span className="text-muted">{plural(p.kills, "kill")}</span>
                              <span className="hidden text-muted sm:inline">{plural(p.knocks, "knock")}</span>
                              {p.damage_dealt != null && (
                                <span className="text-muted" title={`Damage dealt; ${p.damage_taken ?? 0} taken from enemies`}>
                                  {p.damage_dealt.toLocaleString()} dmg
                                </span>
                              )}
                            </li>
                          ))}
                          {!r.players.length && <li className="text-xs text-muted">No player stats.</li>}
                        </ul>
                        <Link href={`/teams/${r.team.slug}`} className="mt-2 inline-block text-[13px] font-semibold text-accent">
                          Team page &rarr;
                        </Link>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
          </div>
        </section>

        <aside className="min-w-0 space-y-12">
          <MatchMvp id={m.id} />
          <section>
            <h2 className="section-title">Top players</h2>
            <div className="mt-4">{ratings.data ? <MatchRatings data={ratings.data} /> : <Loading error={ratings.error} count={6} />}</div>
          </section>
        </aside>
      </div>

      <section className="mx-auto max-w-7xl px-4 pb-8">
        <h2 className="section-title">Kill list</h2>
        <div className="mt-4 overflow-x-auto">{kills.data ? <KillTable list={kills.data} showMatches={false} /> : <Loading error={kills.error} count={6} />}</div>
      </section>
    </>
  );
}
