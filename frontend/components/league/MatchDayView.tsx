"use client";

import Link from "next/link";

import type { KillList } from "@/lib/kills";
import { ratingsPath, type DayRatings } from "@/lib/ratings";
import { dayName, mapName, shortDate, type MatchDayDetail } from "@/lib/league";
import { useApi } from "@/lib/useApi";

import KillTable from "./KillTable";
import Loading, { Skeleton } from "./Loading";
import MatchResultCard from "./MatchResultCard";
import PageHeader from "./PageHeader";
import RatingTable, { StarPlayer } from "./RatingTable";
import StandingsTable from "./StandingsTable";

/** One match day (a session): its table, its matches and its kill list. */
export default function MatchDayView({ id }: { id: number }) {
  const day = useApi<MatchDayDetail>(`/match-days/${id}`);
  const kills = useApi<KillList>(`/kills?session=${id}`);
  const ratings = useApi<DayRatings>(ratingsPath(null, id));
  if (!day.data)
    return (
      <div className="mx-auto max-w-7xl px-4 py-8">
        {day.error ? <Loading error={day.error} /> : <Skeleton className="mb-8 h-24" />}
        {!day.error && <Loading count={8} />}
      </div>
    );
  const d = day.data;
  return (
    <>
      <PageHeader eyebrow="Match day results" title={dayName(d)}>
        {[d.stage, d.group, shortDate(d.date)].filter(Boolean).join(" · ")}
      </PageHeader>
      <div className="mx-auto max-w-7xl px-4 py-8">
        <Link href="/results" className="text-[13px] font-semibold text-accent hover:text-accent-hot">
          &larr; All results
        </Link>
        <section className="mt-6">
          <h2 className="section-title">Matches</h2>
          <ul className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[...d.matches]
              .sort((a, b) => a.number - b.number)
              .map((m) => (
                <li key={m.id}>
                  {m.played ? (
                    <MatchResultCard match={m} label={`${dayName(d)} · Match ${m.number}`} />
                  ) : (
                    <div className="border-t-[3px] border-line bg-panel p-4 text-sm text-muted">
                      <span className="block font-display text-[26px] font-extrabold text-text">{mapName(m.map)}</span>
                      M{m.number} · Not played yet
                    </div>
                  )}
                </li>
              ))}
          </ul>
        </section>
        <section className="mt-14">
          <h2 className="section-title">Day table</h2>
          <div className="mt-4">
            <StandingsTable rows={d.standings} />
          </div>
        </section>
        {ratings.data && ratings.data.matches > 0 && (
          <section className="mt-14">
            <div className="flex items-baseline justify-between gap-3">
              <h2 className="section-title">Top ratings</h2>
              <Link href={`/ratings?session=${id}`} className="text-[15px] font-semibold text-accent hover:text-accent-hot">
                All ratings &rarr;
              </Link>
            </div>
            <div className="mt-4 space-y-4">
              {ratings.data.star != null && (
                <StarPlayer row={ratings.data.players.find((p) => p.player_id === ratings.data!.star)!} label="Player of the session" />
              )}
              <RatingTable board={ratings.data} limit={5} />
            </div>
          </section>
        )}
        <section className="mt-14">
          <h2 className="section-title">Kill list</h2>
          <div className="mt-4">{kills.data ? <KillTable list={kills.data} /> : <Loading error={kills.error} count={6} />}</div>
        </section>
      </div>
    </>
  );
}
