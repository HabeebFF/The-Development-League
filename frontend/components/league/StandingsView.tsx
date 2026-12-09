"use client";

import { useMemo, useState } from "react";

import EmptyState from "@/components/ui/EmptyState";
import Tabs from "@/components/ui/Tabs";
import type { MatchDay, Paged } from "@/lib/api";
import {
  currentSeason,
  dayName,
  overallMovement,
  playedNewestFirst,
  plural,
  rows,
  shortDate,
  standingsTiles,
  updatedAt,
  type Season,
  type SeasonDetail,
  type Standings,
} from "@/lib/league";
import type { PPTable } from "@/lib/pp";
import { useApi } from "@/lib/useApi";

import Loading from "./Loading";
import StandingsTable from "./StandingsTable";

/** The three tiles beside the Standings title: leader, most kills, match days. Loads on its own. */
export function StandingsTiles() {
  const seasons = useApi<Paged<Season>>("/seasons?page_size=100");
  const slug = seasons.data ? (currentSeason(rows(seasons.data))?.slug ?? null) : null;
  const enc = slug ? encodeURIComponent(slug) : null;
  const table = useApi<Standings>(enc && `/seasons/${enc}/standings`);
  const days = useApi<Paged<MatchDay>>(enc && `/match-days?season=${enc}&page_size=100`);
  if (!table.data || !days.data || !table.data.rows.length) return null;
  const t = standingsTiles(table.data.rows, playedNewestFirst(rows(days.data)).length);
  const tile = "flex min-w-0 flex-col bg-panel px-4 py-4 sm:w-[172px]";
  return (
    <dl className="hidden grid-cols-3 gap-0.5 sm:grid">
      {t.leader && (
        <div className={tile}>
          <dt className="kicker text-muted">Leader</dt>
          <dd className="mt-2 font-display text-[34px] leading-none text-accent">{t.leader.tag}</dd>
          <dd className="mt-1 truncate text-xs text-muted">
            {t.leader.points} pts{t.leader.gap != null ? ` · +${t.leader.gap}` : ""}
          </dd>
        </div>
      )}
      {t.kills && (
        <div className={tile}>
          <dt className="kicker text-muted">Most kills</dt>
          <dd className="mt-2 font-display text-[34px] leading-none">{t.kills.kills}</dd>
          <dd className="mt-1 truncate text-xs text-muted">{t.kills.team}</dd>
        </div>
      )}
      <div className={tile}>
        <dt className="kicker text-muted">Match days</dt>
        <dd className="mt-2 font-display text-[34px] leading-none">{t.days}</dd>
        <dd className="mt-1 truncate text-xs text-muted">this season</dd>
      </div>
    </dl>
  );
}

/** How many recent days get a button of their own; older ones are in the drop-down. */
const DAY_BUTTONS = 5;

/** The overall table of every day added up (the default), or one match day's table. */
export default function StandingsView() {
  const seasons = useApi<Paged<Season>>("/seasons?page_size=100");
  const all = seasons.data ? rows(seasons.data) : [];
  const [picked, setPicked] = useState<string | null>(null);
  const slug = picked ?? currentSeason(all)?.slug ?? null;
  // "overall" (the default), a match day id, or null for the latest day.
  const [dayId, setDayId] = useState<number | "overall" | null>("overall");

  const enc = slug ? encodeURIComponent(slug) : null;
  const detail = useApi<SeasonDetail>(enc && `/seasons/${enc}`);
  const days = useApi<Paged<MatchDay>>(enc && `/match-days?season=${enc}&page_size=100`);
  const played = playedNewestFirst(days.data ? rows(days.data) : []);
  const overall = dayId === "overall";
  const day = overall ? null : (played.find((d) => d.id === dayId) ?? played[0] ?? null);
  const table = useApi<Standings>(
    enc && (overall ? `/seasons/${enc}/standings` : day && `/seasons/${enc}/standings?match_day=${day.id}`),
  );
  // Overall only: the latest day's table, to show how far each team moved on it.
  const latest = played[0] ?? null;
  const latestTable = useApi<Standings>(enc && overall && latest ? `/seasons/${enc}/standings?match_day=${latest.id}` : null);
  // Protection Points this period, shown as a column.
  const ppTable = useApi<PPTable>("/pp");
  const pp = useMemo(() => (ppTable.data?.rows.length ? new Map(ppTable.data.rows.map((r) => [r.team.id, r.pp])) : undefined), [ppTable.data]);
  const movement = useMemo(
    () => (overall && table.data && latestTable.data ? overallMovement(table.data.rows, latestTable.data.rows) : undefined),
    [overall, table.data, latestTable.data],
  );

  if (!seasons.data) return <Loading error={seasons.error} count={8} />;
  if (!slug) return <EmptyState title="No season yet">The first season hasn&apos;t started yet.</EmptyState>;
  if (!days.data) return <Loading error={days.error} count={8} />;

  const recent = played.slice(0, DAY_BUTTONS).reverse();
  const older = played.slice(DAY_BUTTONS);
  const updated = updatedAt(table.data?.updated_at ?? null);

  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        {played.length > 0 && (
          <Tabs
            label="Table"
            tabs={[
              { key: "overall", label: "Overall" },
              { key: "day", label: "By day" },
            ]}
            value={overall ? "overall" : "day"}
            onChange={(k) => setDayId(k === "overall" ? "overall" : null)}
          />
        )}
        {played.length > 0 && !overall && (
          <>
            <span className="hidden h-6 w-px bg-line sm:block" aria-hidden />
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="Match day">
              {recent.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  aria-pressed={day?.id === d.id}
                  onClick={() => setDayId(d.id)}
                  className={`min-h-10 border px-3.5 text-[13px] font-semibold transition-colors ${
                    day?.id === d.id ? "border-text bg-text text-accent-ink" : "border-line text-text-2 hover:border-muted"
                  }`}
                >
                  {dayName(d)}
                </button>
              ))}
            </div>
            {older.length > 0 && (
              <select
                aria-label="Older match days"
                className="input min-h-10 w-auto"
                value={older.some((d) => d.id === day?.id) ? day?.id : ""}
                onChange={(e) => e.target.value && setDayId(Number(e.target.value))}
              >
                <option value="">Older days</option>
                {older.map((d) => (
                  <option key={d.id} value={d.id}>
                    {dayName(d)}
                    {d.date ? ` · ${shortDate(d.date)}` : ""}
                  </option>
                ))}
              </select>
            )}
          </>
        )}
        {all.length > 1 && (
          <select
            aria-label="Season"
            className="input min-h-10 w-auto"
            value={slug}
            onChange={(e) => {
              setPicked(e.target.value);
              setDayId("overall");
            }}
          >
            {all.map((s) => (
              <option key={s.slug} value={s.slug}>
                {s.name}
              </option>
            ))}
          </select>
        )}
        {updated && <span className="ml-auto hidden text-sm text-muted md:block">{updated}</span>}
      </div>

      {!day && !overall ? (
        <div className="mt-6">
          <EmptyState title="No matches played yet">The table fills in after the first match day is uploaded.</EmptyState>
        </div>
      ) : (
        <>
          <p className="kicker mt-6 text-muted">
            {day ? `${dayName(day)}${day.date ? ` · ${shortDate(day.date)}` : ""}` : `Overall · ${plural(played.length, "match day")} added up`}
          </p>
          <div className="mt-3">{table.data ? <StandingsTable rows={table.data.rows} movement={movement} pp={pp} /> : <Loading error={table.error} count={8} />}</div>
        </>
      )}
      {detail.data?.scoring && (
        <p className="mt-4 text-[13px] leading-relaxed text-muted">
          Points: {detail.data.scoring.name}, {detail.data.scoring.points_per_kill} per kill.
          {pp && ppTable.data?.period && <> PP: Protection Points for {ppTable.data.period.name}, not part of the total.</>}
          {movement && latest && <> ▲▼ = places moved on {dayName(latest)}.</>}
          {updated && <span className="md:hidden"> {updated}.</span>}
        </p>
      )}
    </>
  );
}
