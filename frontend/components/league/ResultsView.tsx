"use client";

import Link from "next/link";
import { useState } from "react";

import EmptyState from "@/components/ui/EmptyState";
import { mapArt } from "@/components/ui/MatchCard";
import type { MatchDay, MatchSummary, Paged } from "@/lib/api";
import { currentSeason, dayName, mapName, playedNewestFirst, plural, rows, shortDate, teamTag, type Season } from "@/lib/league";
import { groupResults, resultMaps, resultWeeks } from "@/lib/results";
import { useApi } from "@/lib/useApi";

import Loading from "./Loading";
import MatchResultCard from "./MatchResultCard";

/** A match that hasn't been played yet: its map and start time, not a link. */
function Upcoming({ m }: { m: MatchSummary }) {
  const art = mapArt(m.map);
  return (
    <div className="relative overflow-hidden border-t-[3px] border-line bg-panel p-4 opacity-80">
      {art && <span aria-hidden className="absolute inset-0 bg-cover bg-center opacity-15 grayscale" style={{ backgroundImage: `url(${art})` }} />}
      <span className="relative block font-display text-[26px] font-extrabold">{m.map ? mapName(m.map) : `Match ${m.number}`}</span>
      <span className="relative block text-xs text-muted">
        M{m.number} ·{" "}
        {m.scheduled_at ? new Date(m.scheduled_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "Not played yet"}
      </span>
    </div>
  );
}

/** The current season's match days, newest first: the newest as full match cards, older ones as
 * compact rows, with map pills and a week filter. */
export default function ResultsView() {
  const seasons = useApi<Paged<Season>>("/seasons?page_size=100");
  const season = seasons.data ? currentSeason(rows(seasons.data)) : null;
  const days = useApi<Paged<MatchDay>>(season && `/match-days?season=${encodeURIComponent(season.slug)}&page_size=100`);
  const [week, setWeek] = useState<number | null>(null);
  const [map, setMap] = useState<string>("all");

  if (seasons.data && !season) return <EmptyState title="No season yet">The first season hasn&apos;t started yet.</EmptyState>;
  if (!days.data) return <Loading error={seasons.error ?? days.error} count={6} />;
  const played = playedNewestFirst(rows(days.data));
  if (!played.length) return <EmptyState title="No matches played yet">Results show up here after the first match day is uploaded.</EmptyState>;

  const startsOn = season?.starts_on ?? null;
  const weeks = resultWeeks(played, startsOn);
  const maps = resultMaps(played);
  const groups = groupResults(played, { startsOn, week, map: map === "all" ? null : map });

  // Only the newest day gets full cards (each loads its match); older days are compact rows.
  const newestDayId = groups[0]?.days[0]?.day.id ?? null;

  return (
    <>
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="-mx-4 flex min-w-0 gap-1.5 overflow-x-auto px-4 pb-1 [scrollbar-width:none] lg:mx-0 lg:flex-1 lg:flex-wrap lg:px-0" role="group" aria-label="Map">
          {[{ key: "all", label: "All maps" }, ...maps.map((m) => ({ key: m, label: mapName(m) }))].map((t) => (
            <button key={t.key} type="button" aria-pressed={map === t.key} onClick={() => setMap(t.key)} className="pill min-h-10 shrink-0 px-3.5">
              {t.label}
            </button>
          ))}
        </div>
        {weeks.length > 1 && (
          <select
            aria-label="Week"
            className="input min-h-10 shrink-0 lg:!w-48"
            value={week ?? ""}
            onChange={(e) => setWeek(e.target.value ? Number(e.target.value) : null)}
          >
            <option value="">All weeks</option>
            {weeks.map((w) => (
              <option key={w} value={w}>
                Week {w}
              </option>
            ))}
          </select>
        )}
      </div>

      {!groups.length ? (
        <div className="mt-8">
          <EmptyState title="No matches here">Nothing was played on {map === "all" ? "these filters" : mapName(map)}{week ? ` in week ${week}` : ""}.</EmptyState>
        </div>
      ) : (
        <div className="mt-8 space-y-14">
          {groups.map((g) =>
            g.days.map(({ day, matches }) => {
              const meta = [g.week != null ? `Week ${g.week}` : null, day.stage, day.group, plural(matches.filter((m) => m.played).length, "match")]
                .filter(Boolean)
                .join(" · ");
              return (
                <section key={day.id} aria-label={`${g.date ? shortDate(g.date) : "Undated"} ${dayName(day)}`}>
                  <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1 border-b border-line pb-3">
                    <h2 className="flex flex-wrap items-baseline gap-x-3 font-display leading-none">
                      <span className="text-[34px] font-black sm:text-[48px]">{g.date ? shortDate(g.date) : "Undated"}</span>
                      <span className="text-[24px] font-extrabold text-muted sm:text-[30px]">{dayName(day)}</span>
                    </h2>
                    <span className="flex items-center gap-4">
                      <span className="kicker hidden text-muted sm:inline">{meta}</span>
                      <Link href={`/results/${day.id}`} className="text-[15px] font-semibold text-accent hover:text-accent-hot">
                        Day table &rarr;
                      </Link>
                    </span>
                  </div>
                  {day.id === newestDayId ? (
                    <ul className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                      {matches.map((m) => (
                        <li key={m.id}>
                          {m.played ? <MatchResultCard match={m} label={`${dayName(day)} · Match ${m.number}`} /> : <Upcoming m={m} />}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <table className="table">
                      <thead>
                        <tr>
                          <th className="w-16 text-left">Match</th>
                          <th className="text-left">Map</th>
                          <th className="text-left">Booyah</th>
                          <th className="text-right">
                            <span className="sr-only">Open</span>
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {[...matches].reverse().map((m) => (
                          <tr key={m.id}>
                            <td className="kicker text-muted">M{m.number}</td>
                            <td className="kicker text-accent">{mapName(m.map)}</td>
                            <td className="min-w-0">
                              {m.played ? (
                                <span className="flex min-w-0 items-center gap-2.5">
                                  {m.booyah && <span className="plate">{teamTag(m.booyah)}</span>}
                                  <span className="truncate text-[15px] font-semibold">{m.booyah?.name ?? "No Booyah recorded"}</span>
                                </span>
                              ) : (
                                <span className="text-muted">
                                  {m.scheduled_at ? new Date(m.scheduled_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "Not played yet"}
                                </span>
                              )}
                            </td>
                            <td className="text-right">
                              {m.played && (
                                <Link href={`/matches/${m.id}`} className="text-[15px] font-semibold text-accent hover:text-accent-hot">
                                  Open &rarr;
                                </Link>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </section>
              );
            }),
          )}
        </div>
      )}
    </>
  );
}
