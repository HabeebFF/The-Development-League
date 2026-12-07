"use client";

import Link from "next/link";
import { useState } from "react";

import {
  asSpecial,
  cardFileName,
  changeText,
  TIER_LABELS,
  totwText,
  weekLabel,
  type CardDetail as Detail,
} from "@/lib/cards";
import { mapName } from "@/lib/league";
import { matchCount, ratingText, recentTotals, trendTone, type PlayerMatch, type PlayerRatings } from "@/lib/ratings";
import { useApi } from "@/lib/useApi";

import DcBadge from "../dc/DcBadge";
import PinnedMoment from "../dc/PinnedMoment";
import WaitingDc from "../dc/WaitingDc";

import { cardImage } from "./cardImage";
import Loading from "./Loading";
import PlayerCard from "./PlayerCard";
import RatingBadge from "./RatingBadge";
import { TeamMark } from "./TeamBadge";

/** A player's page: name and card up top, recent numbers, rating trend, match log, weapons, best
 * maps, then what each card stat is made of and the overall week by week. */
export default function CardDetail({
  id,
  week,
  as,
  award,
}: {
  id: string;
  week?: string;
  as?: string;
  award?: string;
}) {
  const data = useApi<Detail>(`/cards/${id}${week ? `?week=${week}` : ""}`);
  const ratings = useApi<PlayerRatings>(`/ratings/player/${id}`);
  const [saving, setSaving] = useState(false);
  // Plain unless opened from a special tab (Team of the Week, Rising Stars...).
  const card = data.data && asSpecial(data.data, as, award);
  const special = card && card.tier !== data.data?.tier;

  async function save() {
    if (!card) return;
    setSaving(true);
    try {
      const blob = await cardImage(card);
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = cardFileName(card);
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } finally {
      setSaving(false);
    }
  }

  if (!card)
    return (
      <div className="mx-auto max-w-7xl px-4 py-8">
        <Loading error={data.error} count={4} />
      </div>
    );
  const r = ratings.data;
  const recent = r?.recent ?? [];
  const totals = recentTotals(recent);
  const shooting = data.data?.shooting;
  const tags = [
    ...(special && card.tier === "totw" ? [totwText(card.totw)] : []),
    ...(special && card.tier === "rising" && card.rise ? [`Rising Star · up ${card.rise}`] : []),
    ...(special && card.tier === "icon" ? [`Icon · ${card.streak} weeks`] : []),
    ...(!special && card.totw.length ? [totwText(card.totw)] : []),
  ];
  const sections = [
    ["Overview", "#overview"],
    ["Matches", "#matches"],
    ["Weapons", "#weapons"],
    ["Card", "#card"],
  ];

  return (
    <>
      <section className="hatch relative border-b border-line" id="overview">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-8 sm:py-14 md:grid-cols-[minmax(0,1fr)_auto] md:items-center">
          <div className="order-last min-w-0 md:order-none">
            <p className="flex flex-wrap items-center gap-3">
              {card.team && <TeamMark team={card.team} size="sm" lead />}
              <span className="kicker">
                {card.role_label}
                {card.role_suggested ? " (suggested)" : ""}
                {card.team && (
                  <>
                    {" · "}
                    <Link href={`/teams/${card.team.slug}`} className="hover:underline">
                      {card.team.name}
                    </Link>
                  </>
                )}
              </span>
            </p>
            <h1 className="mt-4 flex flex-wrap items-center font-display text-[56px] leading-[0.86] font-black break-words uppercase sm:text-[120px] lg:text-[168px]">
              {card.name}
              <DcBadge playerId={card.player_id} size={28} />
            </h1>
            {r?.all && (
              <p className="mt-5 flex items-center gap-3 text-[15px] text-text-2">
                <RatingBadge rating={r.all.rating} />
                Average rating over {matchCount(r.all.matches)}.
              </p>
            )}
            {tags.length > 0 && (
              <p className="mt-4 flex flex-wrap gap-2">
                {tags.map((t, i) => (
                  <span key={t} className={`tag ${i === 0 ? "tag-gold" : "tag-outline"}`}>
                    {t}
                  </span>
                ))}
              </p>
            )}
            <WaitingDc playerId={card.player_id} />
            <PinnedMoment playerId={card.player_id} />
          </div>
          <div className="flex flex-col items-center gap-3">
            <PlayerCard card={card} size={1.15} />
            <button className="btn btn-outline btn-sm" onClick={save} disabled={saving}>
              {saving ? "Saving..." : "Save as image"}
            </button>
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-7xl px-4">
        <nav className="tabs mt-6 sm:mt-10" aria-label={`${card.name} sections`}>
          {sections.map(([label, href], i) => (
            <a key={label} href={href} className={`tab ${i === 0 ? "border-accent! text-text!" : ""}`}>
              {label}
            </a>
          ))}
        </nav>

        {recent.length > 0 && (
          <>
            <div className="mt-6 grid grid-cols-3 gap-px lg:grid-cols-6">
              <Tile label="Kills" value={totals.kills} />
              <Tile label="Kills / match" value={totals.kpm ?? "–"} />
              <Tile label="Damage / match" value={totals.damage == null ? "–" : totals.damage.toLocaleString()} />
              <Tile label="Headshot %" value={shooting?.hs_pct == null ? "–" : shooting.hs_pct} />
              <Tile label="Knocks" value={shooting ? shooting.knocks : "–"} />
              <Tile label="Booyahs" value={totals.booyahs} />
            </div>
            <p className="mt-2 text-xs text-muted">
              Kills, damage and Booyahs over the last {matchCount(totals.matches)}; headshots and knocks over the card&apos;s four weeks.
            </p>
          </>
        )}

        <div className="mt-12 grid gap-12 lg:grid-cols-[minmax(0,1fr)_410px]">
          <div className="min-w-0 space-y-12">
            {recent.length > 0 && <Trend recent={recent} />}
            {recent.length > 0 && <MatchLog recent={recent} />}
          </div>
          <div className="space-y-12">
            {shooting && shooting.weapons.length > 0 && <Weapons s={shooting} />}
            {r && r.maps.length > 0 && <BestMaps maps={r.maps} />}
          </div>
        </div>

        <section id="card" className="mt-14 scroll-mt-24">
          <h2 className="section-title">{TIER_LABELS[card.tier]} card</h2>
          <p className="mt-2 text-sm text-muted">
            Week of {weekLabel(card.week)} · {card.matches} matches in the last four weeks, {card.week_matches} this week
          </p>
          {card.stale && (
            <p className="mt-2 text-sm text-muted">Not enough matches this week, so these are the numbers from their last card.</p>
          )}
          <div className="mt-6 grid gap-10 lg:grid-cols-2">
            <div>
              <ul className="divide-y divide-line border-y border-line">
                {card.stats.map((s) => (
                  <li key={s.key} className={`flex items-center gap-3 py-2.5 ${s.stale ? "opacity-60" : ""}`}>
                    <span className="w-10 text-right font-display text-3xl leading-none font-black">{s.rating ?? "–"}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold">
                        {s.label} <span className="font-mono text-xs text-muted">{s.key}</span>
                        {s.key === "NAD" && <span className="tag tag-gold ml-2">Grenader extra</span>}
                      </span>
                      <span className="block text-xs text-muted">{s.detail}</span>
                    </span>
                    {s.change ? <span className={`text-sm font-bold ${s.change > 0 ? "text-ok" : "text-bad"}`}>{changeText(s.change)}</span> : null}
                  </li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-muted">
                Each stat ranks the player against everyone with at least four matches in the last four weeks: about 40 is the
                league&apos;s lowest, 99 the best. Players with few matches are pulled towards the average. The overall rating
                weighs the stats that matter most for the role.
              </p>
            </div>
            {card.history.length > 1 && <History history={card.history} current={card.week} />}
          </div>
        </section>
      </div>
    </>
  );
}

function Tile({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-panel px-4 py-4 sm:px-5">
      <p className="font-display text-4xl leading-none font-black tabular-nums sm:text-5xl">{value}</p>
      <p className="mt-2 font-mono text-[10px] tracking-[0.14em] text-muted uppercase">{label}</p>
    </div>
  );
}

const TREND = { gold: "bg-accent", light: "bg-text-2", dark: "bg-panel-3" } as const;

/** Ratings in the last matches as bars, 9+ in gold. */
function Trend({ recent }: { recent: PlayerMatch[] }) {
  return (
    <section>
      <div className="flex items-end justify-between gap-3">
        <h2 className="section-title">Rating trend</h2>
        <p className="hidden font-mono text-[11px] tracking-[0.14em] text-muted uppercase sm:block">
          Last {recent.length} matches · 9+ in gold
        </p>
      </div>
      <ol className="mt-6 flex h-48 items-end gap-1.5">
        {recent.map((m) => (
          <li key={m.match} className="flex h-full max-w-16 flex-1 flex-col justify-end">
            <Link href={`/matches/${m.match}`} className="flex h-full flex-col justify-end" title={`${m.label}: ${ratingText(m.rating)}`}>
              <span className="mb-1.5 hidden text-center font-mono text-[11px] text-text-2 sm:block">{ratingText(m.rating)}</span>
              <span className={`block transition-opacity hover:opacity-80 ${TREND[trendTone(m.rating)]}`} style={{ height: `${Math.max(8, (m.rating / 10) * 100)}%` }} />
            </Link>
          </li>
        ))}
      </ol>
      <p className="mt-2 flex justify-between text-xs text-muted">
        <span>{matchCount(recent.length)} ago</span>
        <span>Latest</span>
      </p>
    </section>
  );
}

const TH = "py-3 font-mono text-[11px] font-medium tracking-[0.14em] text-muted uppercase";

function MatchLog({ recent }: { recent: PlayerMatch[] }) {
  return (
    <section id="matches" className="scroll-mt-24">
      <h2 className="section-title">Match log</h2>
      <table className="mt-4 w-full text-[15px]">
        <thead>
          <tr className="border-b border-line text-left">
            <th className={`${TH} pl-2.5`}>Match</th>
            <th className={`${TH} hidden sm:table-cell`}>Map</th>
            <th className={`${TH} text-right`}>
              <span className="sm:hidden">Pl</span>
              <span className="hidden sm:inline">Place</span>
            </th>
            <th className={`${TH} text-right`}>
              <span className="sm:hidden">K</span>
              <span className="hidden sm:inline">Kills</span>
            </th>
            <th className={`${TH} text-right`}>
              <span className="sm:hidden">Dmg</span>
              <span className="hidden sm:inline">Damage</span>
            </th>
            <th className={`${TH} pr-2.5 text-right`}>
              <span className="sm:hidden">Rtg</span>
              <span className="hidden sm:inline">Rating</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {[...recent].reverse().map((m) => (
            <tr key={m.match} className="border-b border-line">
              <td className="py-3.5 pl-2.5">
                <Link href={`/matches/${m.match}`} className="font-semibold hover:text-accent">
                  {m.label}
                </Link>
                <span className="block font-mono text-[10px] tracking-[0.14em] text-accent uppercase sm:hidden">{mapName(m.map)}</span>
              </td>
              <td className="hidden py-3.5 font-mono text-[11px] tracking-[0.14em] text-accent uppercase sm:table-cell">{mapName(m.map)}</td>
              <td className="py-3.5 text-right text-text-2 tabular-nums">{m.placement ? `#${m.placement}` : "–"}</td>
              <td className="py-3.5 text-right text-text-2 tabular-nums">{m.kills}</td>
              <td className="py-3.5 text-right text-text-2 tabular-nums">{m.damage == null ? "–" : m.damage.toLocaleString()}</td>
              <td className="py-3.5 pr-2.5 text-right">
                <RatingBadge rating={m.rating} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Kill share by weapon over the card's four weeks: the main weapon's bar in gold. */
function Weapons({ s }: { s: NonNullable<Detail["shooting"]> }) {
  return (
    <section id="weapons" className="scroll-mt-24">
      <h2 className="section-title">Weapons</h2>
      <ul className="mt-5 space-y-4">
        {s.weapons.map((w, i) => (
          <li key={w.id} className="grid grid-cols-[84px_minmax(0,1fr)_44px] items-center gap-3 text-[15px]" title={`${w.kills} kills · ${w.knocks} knocks`}>
            <span className="truncate font-semibold">{w.name}</span>
            <span className="h-2.5 bg-panel-3">
              <span className={`block h-full ${i === 0 ? "bg-accent" : "bg-muted"}`} style={{ width: `${w.share}%` }} />
            </span>
            <span className="text-right text-text-2 tabular-nums">{w.share}%</span>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-xs text-muted">
        Kills and knocks, {day(s.start)} to {day(s.end)} ({matchCount(s.matches)}). Headshot rate {s.hs_pct == null ? "–" : `${s.hs_pct}%`}: {s.headshots}{" "}
        of {s.knocks} knocks (the game only marks headshots on knocks).
      </p>
    </section>
  );
}

function BestMaps({ maps }: { maps: PlayerRatings["maps"] }) {
  return (
    <section>
      <h2 className="section-title">Best maps</h2>
      <ul className="mt-4">
        {maps.map((m) => (
          <li key={m.map} className="flex items-center gap-4 border-b border-line py-4">
            <span className="w-24 font-mono text-[11px] tracking-[0.14em] text-accent uppercase">{m.name}</span>
            <span className="flex-1 text-sm text-muted">
              <b className="mr-1.5 text-lg font-bold text-text tabular-nums">{m.kills_per_match.toFixed(1)}</b>kills / match
            </span>
            <RatingBadge rating={m.rating} />
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Overall rating week by week: one line, the latest value labelled, every week on hover. */
function History({
  history,
  current,
}: {
  history: Detail["history"];
  current: string;
}) {
  const w = 420;
  const h = 150;
  const pad = { l: 34, r: 40, t: 14, b: 26 };
  const values = history.map((p) => p.overall);
  const lo = Math.max(40, Math.floor((Math.min(...values) - 3) / 5) * 5);
  const hi = Math.min(99, Math.ceil((Math.max(...values) + 3) / 5) * 5);
  const x = (i: number) =>
    pad.l + (i * (w - pad.l - pad.r)) / Math.max(1, history.length - 1);
  const y = (v: number) =>
    pad.t + ((hi - v) * (h - pad.t - pad.b)) / Math.max(1, hi - lo);
  const last = history[history.length - 1];
  const ticks = [lo, Math.round((lo + hi) / 2), hi];
  return (
    <div className="mt-8">
      <h3 className="font-display text-xl uppercase">
        Overall rating, week by week
      </h3>
      <svg
        viewBox={`0 0 ${w} ${h}`}
        className="mt-2 w-full"
        role="img"
        aria-label={`Overall rating from ${values[0]} to ${last.overall}`}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line
              x1={pad.l}
              x2={w - pad.r}
              y1={y(t)}
              y2={y(t)}
              stroke="var(--line)"
              strokeWidth={1}
            />
            <text
              x={pad.l - 6}
              y={y(t) + 4}
              textAnchor="end"
              fontSize={11}
              fill="var(--muted)"
            >
              {t}
            </text>
          </g>
        ))}
        <polyline
          points={history.map((p, i) => `${x(i)},${y(p.overall)}`).join(" ")}
          fill="none"
          stroke="var(--accent)"
          strokeWidth={2}
          strokeLinejoin="round"
        />
        {history.map((p, i) => (
          <g key={p.week}>
            <circle
              cx={x(i)}
              cy={y(p.overall)}
              r={p.week === current ? 5 : 4}
              fill="var(--accent)"
              stroke="var(--panel)"
              strokeWidth={2}
            />
            {/* A bigger invisible target carries the hover text. */}
            <circle cx={x(i)} cy={y(p.overall)} r={14} fill="transparent">
              <title>{`${weekLabel(p.week)}: ${p.overall}`}</title>
            </circle>
          </g>
        ))}
        <text
          x={x(history.length - 1) + 9}
          y={y(last.overall) + 4}
          fontSize={12}
          fontWeight={700}
          fill="var(--text)"
        >
          {last.overall}
        </text>
        <text x={pad.l} y={h - 6} fontSize={11} fill="var(--muted)">
          {weekLabel(history[0].week)}
        </text>
        <text
          x={w - pad.r}
          y={h - 6}
          fontSize={11}
          textAnchor="end"
          fill="var(--muted)"
        >
          {weekLabel(last.week)}
        </text>
      </svg>
    </div>
  );
}

const day = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
