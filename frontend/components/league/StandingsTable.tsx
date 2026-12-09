import Link from "next/link";

import type { StandingRow } from "@/lib/league";
import { signed } from "@/lib/pp";
import { Movement } from "@/components/ui/RankBadge";
import UiRankBadge from "@/components/ui/RankBadge";
import TeamCoin from "@/components/dc/TeamCoin";

import { TeamMark } from "./TeamBadge";

/** A rank number; #1 in gold. */
export function RankBadge({ rank }: { rank: number }) {
  return <UiRankBadge rank={rank} />;
}

/** Placements in recent matches: a Booyah is solid gold, top three outlined. */
export function Form({ placements, className = "justify-end" }: { placements: number[]; className?: string }) {
  return (
    <span className={`flex gap-1 ${className}`}>
      {placements.map((p, i) => (
        <span
          key={i}
          className={`flex h-6 w-6 items-center justify-center text-[11px] font-bold tabular-nums ${
            p === 1 ? "bg-accent text-accent-ink" : p <= 3 ? "border border-line text-text" : "bg-panel-2 text-muted"
          }`}
          title={p === 1 ? "Booyah" : `Placed ${p}`}
        >
          {p}
        </span>
      ))}
    </span>
  );
}

function PP({ value }: { value: number | undefined }) {
  if (value === undefined) return <span className="text-muted">–</span>;
  return <span className={value < 0 ? "text-down" : ""}>{signed(value)}</span>;
}

/** The team cell: plate, name (with its DC coin) and the movement arrow. */
function TeamCell({ r, movement }: { r: StandingRow; movement?: Map<number, number | null> }) {
  return (
    <Link href={`/teams/${r.team.slug}`} className="flex min-w-0 items-center gap-3.5 hover:text-accent">
      <TeamMark team={r.team} lead={r.rank === 1} />
      <span className="flex min-w-0 items-center gap-2">
        <span className="truncate text-[15px] font-semibold">{r.team.name}</span>
        <TeamCoin teamId={r.team.id} />
        {movement && <Movement by={movement.get(r.team.id)} />}
      </span>
    </Link>
  );
}

/**
 * The league table as in the design: 52px rows on hairlines, big Big Shoulders ranks (#1 in gold),
 * team plates, numbers right-aligned and muted, the total in white. Below tablet width each team
 * is one row with its Booyahs, kills and PP underneath. ``compact`` keeps rank, team, Booyahs,
 * kills and points only.
 */
export default function StandingsTable({
  rows,
  compact = false,
  movement,
  pp,
}: {
  rows: StandingRow[];
  compact?: boolean;
  /** Places moved since the last match day, by team id (overall table only). */
  movement?: Map<number, number | null>;
  /** Protection Points this period, by team id. */
  pp?: Map<number, number>;
}) {
  if (!rows.length) return <p className="text-sm text-muted">No results yet.</p>;
  const th = "sticky top-[var(--header-h)] z-10 bg-bg";
  const td = "text-right text-muted";
  return (
    <>
      {/* Tablet and up: the table. */}
      <div className="hidden md:block">
      <table className="table">
        <thead>
          <tr>
            <th className={`${th} w-16 text-left`}>#</th>
            <th className={`${th} text-left`}>Team</th>
            {!compact && <th className={`${th} text-right`} title="Matches played">Played</th>}
            <th className={`${th} text-right`}>Booyah</th>
            <th className={`${th} text-right`}>Kills</th>
            {!compact && <th className={`${th} text-right`} title="Placement points">Placement</th>}
            {!compact && <th className={`${th} hidden text-right xl:table-cell`} title="Kill points">Kill pts</th>}
            {pp && <th className={`${th} text-right`} title="Protection Points this period">PP</th>}
            <th className={`${th} text-right text-text`}>Total</th>
            {!compact && (
              <th className={`${th} hidden text-right lg:table-cell`} title="Placements in the last five matches">
                Form
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.team.id}>
              <td>
                <UiRankBadge rank={r.rank} className="w-auto justify-start" />
              </td>
              <td>
                <TeamCell r={r} movement={movement} />
              </td>
              {!compact && <td className={td}>{r.matches_played}</td>}
              <td className={td}>{r.booyahs}</td>
              <td className={td}>{r.kills}</td>
              {!compact && <td className={td}>{r.placement_points}</td>}
              {!compact && <td className={`${td} hidden xl:table-cell`}>{r.kill_points}</td>}
              {pp && (
                <td className={td}>
                  <PP value={pp.get(r.team.id)} />
                </td>
              )}
              <td className="text-right text-[17px] font-bold text-text">{r.total_points}</td>
              {!compact && (
                <td className="hidden lg:table-cell">
                  <Form placements={r.form} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      </div>

      {/* Phones: one row per team, the numbers on a line underneath. */}
      <div className="md:hidden">
        <div className="flex justify-between border-b border-line pb-2 font-mono text-[10.5px] tracking-[0.1em] text-muted uppercase">
          <span># Team</span>
          <span>Total</span>
        </div>
        <ol>
          {rows.map((r) => {
            const bits = [
              `${r.booyahs} Booyah`,
              `${r.kills} kills`,
              ...(pp && pp.get(r.team.id) !== undefined ? [`PP ${signed(pp.get(r.team.id)!)}`] : []),
              ...(!compact ? [`${r.matches_played} played`] : []),
            ];
            return (
              <li key={r.team.id} className={`-mx-4 flex min-h-16 items-center gap-3 border-b border-line-soft px-4 ${r.rank === 1 ? "bg-panel" : ""}`}>
                <UiRankBadge rank={r.rank} className="w-11 justify-start text-[34px]" />
                <TeamMark team={r.team} lead={r.rank === 1} />
                <Link href={`/teams/${r.team.slug}`} className="min-w-0 flex-1">
                  <span className="flex min-w-0 items-center gap-1.5">
                    <span className="truncate text-[15px] font-semibold">{r.team.name}</span>
                    <TeamCoin teamId={r.team.id} />
                    {movement && <Movement by={movement.get(r.team.id)} />}
                  </span>
                  <span className="block truncate text-xs text-muted tabular-nums">{bits.join(" · ")}</span>
                </Link>
                <span className="text-[22px] font-bold tabular-nums">{r.total_points}</span>
              </li>
            );
          })}
        </ol>
      </div>
    </>
  );
}
