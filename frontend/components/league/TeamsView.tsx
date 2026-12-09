"use client";

import Link from "next/link";
import { useState } from "react";

import EmptyState from "@/components/ui/EmptyState";
import type { Paged } from "@/lib/api";
import { currentSeason, plural, rows, teamsByRank, type Season, type Standings, type Team } from "@/lib/league";
import { useApi } from "@/lib/useApi";

import { Skeleton } from "./Loading";
import { Form } from "./StandingsTable";
import { TeamMark } from "./TeamBadge";

function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="h-[18px] w-[18px] shrink-0 text-muted" aria-hidden>
      <circle cx="11" cy="11" r="6.5" />
      <path d="m16 16 4.5 4.5" />
    </svg>
  );
}

/** Last-five placements as small squares (phone cards): Booyah gold, top three light, the rest dark. */
function FormSquares({ placements }: { placements: number[] }) {
  return (
    <span className="flex gap-1" aria-label={`Last ${placements.length} maps: ${placements.join(", ")}`}>
      {placements.map((p, i) => (
        <span key={i} className={`h-3 w-3 ${p === 1 ? "bg-accent" : p <= 3 ? "bg-text-2" : "bg-panel-3"}`} title={p === 1 ? "Booyah" : `Placed ${p}`} />
      ))}
    </span>
  );
}

/** Every league team, ranked by the current season's table, with a search and a "Start a team" link. */
export default function TeamsView() {
  const teams = useApi<Paged<Team>>("/teams?page_size=100");
  // The overall table, for each team's current rank and points (the same reads Standings makes).
  const seasons = useApi<Paged<Season>>("/seasons?page_size=100");
  const season = seasons.data ? currentSeason(rows(seasons.data)) : null;
  const table = useApi<Standings>(season && `/seasons/${encodeURIComponent(season.slug)}/standings`);
  const [q, setQ] = useState("");

  if (teams.error) return <p className="text-down" role="alert">{teams.error}</p>;
  if (!teams.data)
    return (
      <div className="grid gap-2">
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton key={i} className="h-20" />
        ))}
      </div>
    );
  const all = rows(teams.data);
  if (!all.length) return <EmptyState title="No teams yet">Teams show up here once staff add them.</EmptyState>;
  const list = teamsByRank(all, table.data?.rows ?? [], q);

  return (
    <div>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-end">
        <label className="flex h-12 items-center gap-2.5 border border-line px-4 focus-within:border-accent sm:w-[320px]">
          <SearchIcon />
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={`Search ${plural(all.length, "team")}`}
            aria-label="Search teams"
            className="min-w-0 flex-1 bg-transparent text-sm text-text outline-none placeholder:text-muted"
          />
        </label>
        <Link href="/create-team" className="btn btn-outline hidden sm:inline-flex">
          Start a team
        </Link>
      </div>

      {!list.length && <p className="mt-8 text-muted">No team matches “{q}”.</p>}

      {/* Desktop: the ranked list. */}
      {list.length > 0 && (
        <div className="mt-6 hidden md:block">
          <div className="grid grid-cols-[84px_80px_minmax(0,1fr)_150px_110px_110px_80px_130px] items-center border-b border-line pb-3 font-mono text-[11px] tracking-[0.14em] text-muted uppercase">
            <span>Rank</span>
            <span />
            <span>Team</span>
            <span>Last 5 maps</span>
            <span>Booyah</span>
            <span>Kills</span>
            <span className="text-right">Pts</span>
            <span />
          </div>
          <ul>
            {list.map(({ team, row }) => (
              <li key={team.id}>
                <Link
                  href={`/teams/${team.slug}`}
                  className="group grid grid-cols-[84px_80px_minmax(0,1fr)_150px_110px_110px_80px_130px] items-center border-b border-line py-5 transition-colors hover:bg-panel"
                >
                  <span className={`font-display text-5xl leading-none font-black ${row?.rank === 1 ? "text-accent" : "text-dim"}`}>
                    {row ? String(row.rank).padStart(2, "0") : "–"}
                  </span>
                  <TeamMark team={team} size="md" lead={row?.rank === 1} />
                  <span className="min-w-0 truncate font-display text-3xl leading-none font-extrabold uppercase">{team.name}</span>
                  {row?.form?.length ? <Form placements={row.form.slice(-5)} className="justify-start" /> : <span className="text-muted">–</span>}
                  <span className="text-text-2">{row ? `${row.booyahs} Booyah` : "–"}</span>
                  <span className="text-text-2">{row ? `${row.kills} kills` : "–"}</span>
                  <span className="text-right text-xl font-bold tabular-nums">{row ? row.total_points : "–"}</span>
                  <span className="text-right text-[15px] font-semibold text-accent group-hover:underline">Team page →</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Phone: two-up cards. */}
      {list.length > 0 && (
        <ul className="mt-4 grid grid-cols-2 gap-2 md:hidden">
          {list.map(({ team, row }) => (
            <li key={team.id}>
              <Link href={`/teams/${team.slug}`} className="card card-hover flex h-full flex-col gap-2 p-3.5">
                <span className="flex items-start justify-between">
                  <TeamMark team={team} size="sm" lead={row?.rank === 1} />
                  {row && <span className={`font-display text-3xl leading-none font-black ${row.rank === 1 ? "text-accent" : "text-dim"}`}>#{row.rank}</span>}
                </span>
                <span className="mt-1 font-display text-xl leading-tight font-extrabold break-words uppercase">{team.name}</span>
                {row && (
                  <span className="text-xs text-muted">
                    {`${row.booyahs} Booyah`} · {row.kills} kills
                  </span>
                )}
                {row?.form?.length ? <FormSquares placements={row.form.slice(-5)} /> : null}
              </Link>
            </li>
          ))}
        </ul>
      )}

      <p className="mt-4 font-mono text-[11px] tracking-[0.14em] text-muted uppercase md:hidden">Form = last 5 maps · gold square = Booyah</p>
      <div className="mt-6 border border-dashed border-line p-4 md:hidden">
        <p className="font-display text-2xl font-extrabold uppercase">Got a squad?</p>
        <p className="mt-1 text-sm text-text-2">Create your team with 4 to 6 players and their game UIDs, then sign up for scrims.</p>
        <Link href="/create-team" className="mt-3 inline-block text-[15px] font-semibold text-accent">
          Start a team →
        </Link>
      </div>
    </div>
  );
}
