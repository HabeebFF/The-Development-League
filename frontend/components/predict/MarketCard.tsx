"use client";

import Link from "next/link";
import { useState } from "react";

import { TeamMark } from "@/components/league/TeamBadge";
import { closesIn, MARKET_STATUS, ONE_WINNER, OWN_CHOICES, pickBlocked, showOdds, toPick, type Market, type Outcome } from "@/lib/predictions";

import { useOddsFormat } from "./oddsFormat";
import { useSlip } from "./slip";

const FOLDED = 4;

/** One market in a list: its choices with odds (tap one to add it to the bet slip), and when
 * it closes. Open markets list the likeliest choices first and fold the rest. */
export default function MarketCard({ market, now, fold = true }: { market: Market; now: number; fold?: boolean }) {
  const [all, setAll] = useState(false);
  const open = market.accepting;
  // Shortest odds first while it's open; settled markets keep their order so the winner reads in place.
  const choices = open ? [...market.outcomes].sort((a, b) => Number(a.odds) - Number(b.odds)) : market.outcomes;
  const folded = fold && !all && choices.length > FOLDED + 1;
  const shown = folded ? choices.slice(0, FOLDED) : choices;
  return (
    <div className="card p-4 sm:p-5">
      <Link href={`/predict/markets/${market.id}`} className="group flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="kicker">{market.category_label}</p>
          <p className="mt-1 font-display text-2xl leading-none font-extrabold uppercase group-hover:text-accent">{market.title}</p>
        </div>
        <span className={`shrink-0 font-mono text-[11px] tracking-[0.14em] uppercase ${open ? "text-text-2" : "text-muted"}`}>
          {open ? closesIn(market.closes_at, now) : MARKET_STATUS[market.status]}
        </span>
      </Link>
      <ol className="mt-3 border-t border-line">
        {shown.map((o, i) => (
          <Choice key={o.id} market={market} outcome={o} index={i} />
        ))}
      </ol>
      {folded && (
        <button type="button" onClick={() => setAll(true)} className="mt-3 text-[15px] font-semibold text-accent hover:underline">
          All {choices.length} →
        </button>
      )}
      {open && ONE_WINNER.has(market.category) && market.category !== "BOOYAH" && (
        <p className="mt-2 text-xs text-muted">If someone not listed wins it, every pick on this market loses.</p>
      )}
      {market.blocked && open && <p className="mt-2 text-xs text-muted">{market.blocked}</p>}
      {!market.blocked && !!market.blocked_outcomes?.length && open && <p className="mt-2 text-xs text-muted">{OWN_CHOICES}</p>}
      {market.predictions > 0 && (
        <p className="mt-2 text-xs text-muted">
          {market.predictions} prediction{market.predictions === 1 ? "" : "s"}
        </p>
      )}
    </div>
  );
}

/** A choice row: place in the list, team plate, the full name (wrapping, never cut) and the odds box. */
function Choice({ market, outcome: o, index }: { market: Market; outcome: Outcome; index: number }) {
  const slip = useSlip();
  const [format] = useOddsFormat();
  const on = slip.has(o.id);
  const won = market.winners.includes(o.id);
  const can = market.accepting && o.is_active && !pickBlocked(market, o);
  return (
    <li className="border-b border-line">
      <button
        type="button"
        disabled={!can}
        aria-pressed={on}
        onClick={() => slip.toggle(toPick(market, o))}
        className={`group flex min-h-14 w-full items-center gap-3 py-1.5 text-left text-[15px] ${o.is_active ? "" : "opacity-40"} ${can ? "" : "cursor-default"}`}
      >
        <span className="hidden w-7 shrink-0 font-display text-2xl leading-none font-black text-dim sm:block">{String(index + 1).padStart(2, "0")}</span>
        {o.team && <TeamMark team={o.team} />}
        <span className="min-w-0 flex-1 leading-tight font-semibold">{o.label}</span>
        {won && <span className="tag tag-gold">Won</span>}
        <Odds on={on} can={can}>
          {showOdds(o.odds, format)}
        </Odds>
      </button>
    </li>
  );
}

/** A two-choice market on one line: what it's about, then both choices with their odds. */
export function MarketRow({ market }: { market: Market }) {
  const [a, b] = market.outcomes;
  return (
    <div className="flex flex-col gap-2 border-b border-line py-3.5 last:border-0 sm:flex-row sm:items-center">
      <Link href={`/predict/markets/${market.id}`} className="min-w-0 flex-1 hover:text-accent">
        <span className="block font-mono text-[11px] tracking-[0.14em] text-muted uppercase">{market.category_label}</span>
        <span className="block font-semibold leading-tight">{market.title}</span>
      </Link>
      <div className="grid grid-cols-2 gap-1.5 sm:w-[22rem] sm:shrink-0">
        <RowChoice market={market} outcome={a} />
        <RowChoice market={market} outcome={b} />
      </div>
      {market.blocked && market.accepting && <p className="text-xs text-muted sm:hidden">{market.blocked}</p>}
    </div>
  );
}

/** A short label for a two-way choice: "Yes", "Over 19.5", "Berserk -2.5", else the label. */
function short(label: string): string {
  const m = label.match(/^(Yes|No)\b/);
  if (m) return m[1];
  const over = label.match(/(Over|Under) [\d.]+/);
  if (over) return over[0];
  return label.replace(/: (\d+) or more kills$/, ": $1+").replace(/: (\d+) or fewer kills$/, ": $1 or less");
}

function RowChoice({ market, outcome: o }: { market: Market; outcome: Outcome }) {
  const slip = useSlip();
  const [format] = useOddsFormat();
  const on = slip.has(o.id);
  const won = market.winners.includes(o.id);
  const can = market.accepting && o.is_active && !pickBlocked(market, o);
  return (
    <button
      type="button"
      disabled={!can}
      aria-pressed={on}
      aria-label={`${o.label}, odds ${showOdds(o.odds, format)}`}
      onClick={() => slip.toggle(toPick(market, o))}
      className={`group flex min-h-11 items-center gap-2 text-left text-sm ${o.is_active ? "" : "opacity-40"} ${can ? "" : "cursor-default"}`}
    >
      {o.team && <TeamMark team={o.team} />}
      <span className="min-w-0 flex-1 truncate text-text-2">
        {short(o.label)}
        {won && <span className="tag tag-gold ml-1.5">Won</span>}
      </span>
      <Odds on={on} can={can}>
        {showOdds(o.odds, format)}
      </Odds>
    </button>
  );
}

/** The odds box: dark, gold when it's on the bet slip. */
function Odds({ on, can, children }: { on: boolean; can: boolean; children: React.ReactNode }) {
  return (
    <span
      className={`flex h-11 w-24 shrink-0 items-center justify-center text-[17px] font-bold tabular-nums transition-colors ${
        on ? "bg-accent text-accent-ink" : `bg-panel-3 text-text ${can ? "group-hover:bg-line" : ""}`
      }`}
    >
      {children}
    </span>
  );
}
