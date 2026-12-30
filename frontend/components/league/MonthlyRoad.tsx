"use client";

import Link from "next/link";
import { useState } from "react";

import { api } from "@/lib/api";
import { windowText } from "@/lib/socials";
import {
  gateText,
  type MonthlyPage,
  naira,
  type Pot,
  potFill,
  poolText,
  weekText,
} from "@/lib/monthly";
import { useApi } from "@/lib/useApi";

import { SkeletonRows } from "./Loading";

const lagosToday = () =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Africa/Lagos" }).format(
    new Date(),
  );

/** The Road: every team's score (results + team posts + player posts), the seeds line, the
 * next tournament's prize pool and how to score. */
export default function MonthlyRoad() {
  const { data, error } = useApi<MonthlyPage>("/monthly");
  if (error) return <p className="text-bad">{error}</p>;
  if (!data) return <SkeletonRows count={6} />;
  const road = data.road;
  if (!road)
    return (
      <p className="text-muted">The first Road starts soon. Check back here.</p>
    );
  const seeds = road.table.filter((r) => r.seed).length;

  return (
    <div className="space-y-6">
      <div className="card card-rule p-5">
        <p className="text-sm text-muted">{road.name}</p>
        <p className="mt-1 text-sm">
          The top {road.seeds} teams go straight to the semi-finals of{" "}
          {road.tournament ? road.tournament.name : "next month's tournament"}.
          Everyone else can enter the open qualifier.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <span className="chip chip-gold">
            Prize pool {poolText(road.pool)}
          </span>
          <span className="chip">{weekText(road, lagosToday())}</span>
          <span className="chip">#{road.hashtag}</span>
          {road.tdl_handles.instagram && (
            <span className="chip">IG @{road.tdl_handles.instagram}</span>
          )}
          {road.tdl_handles.tiktok && (
            <span className="chip">TikTok @{road.tdl_handles.tiktok}</span>
          )}
          {road.tournament && (
            <Link
              href={`/tournaments/${road.tournament.slug}`}
              className="chip chip-hot"
            >
              {road.tournament.name}
            </Link>
          )}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div className="card overflow-x-auto p-4">
          <h2 className="font-display text-2xl uppercase">The table</h2>
          <p className="text-xs text-muted">
            TDL results /{road.weights.results} (average points per scrim match)
            · Team posts /{road.weights.team_posts} · Player posts /
            {road.weights.player_posts} (best {road.best_players} players)
          </p>
          <table className="mt-3 w-full text-sm tabular-nums">
            <thead>
              <tr className="text-left text-xs text-muted uppercase">
                <th className="py-2 pr-2">#</th>
                <th className="pr-2">Team</th>
                <th className="hidden pr-2 sm:table-cell">Results</th>
                <th className="hidden pr-2 sm:table-cell">Team posts</th>
                <th className="hidden pr-2 sm:table-cell">Player posts</th>
                <th className="text-right">Score</th>
              </tr>
            </thead>
            <tbody>
              {road.table.map((r, i) => (
                <tr
                  key={r.team.id}
                  className={`border-t ${i === seeds - 1 && r.seed ? "border-b-2 border-b-accent" : ""} border-line ${r.eligible ? "" : "opacity-60"}`}
                >
                  <td className="py-2 pr-2 text-muted">{r.rank ?? "–"}</td>
                  <td className="pr-2">
                    <Link
                      href={`/teams/${r.team.slug}`}
                      className="font-semibold"
                    >
                      {r.team.name}
                    </Link>
                    {r.seed && (
                      <span className="ml-2 chip chip-gold">Seed</span>
                    )}
                    <span className="block text-xs text-muted">
                      {r.matches} matches · avg {r.average} · posts{" "}
                      {r.team_posts} + players {r.player_posts}
                    </span>
                    {!r.eligible && (
                      <span className="block text-xs text-bad">
                        {gateText(r, road)}
                      </span>
                    )}
                  </td>
                  <td className="hidden pr-2 sm:table-cell">{r.results}</td>
                  <td className="hidden pr-2 sm:table-cell">{r.team_score}</td>
                  <td className="hidden pr-2 sm:table-cell">
                    {r.player_score}
                  </td>
                  <td className="text-right font-display text-lg font-extrabold text-accent">
                    {r.eligible ? r.score : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-3 text-xs text-muted">
            To be a seed: approved, not suspended, 4+ players,{" "}
            {road.min_matches}+ scrim matches, and the team account made its{" "}
            {road.posts_per_week.team} posts in every week but{" "}
            {road.missed_weeks_allowed}.
          </p>
        </div>

        <div className="space-y-6">
          {road.pots && !road.pool_fixed && (
            <div className="card p-4">
              <h2 className="font-display text-2xl uppercase">
                The prize pool
              </h2>
              <p className="mt-1 text-xs text-muted">
                Grows with this Road&apos;s reach on each platform (views,
                likes, comments, shares). Each platform fills its own pot, up to{" "}
                {naira(road.pots.instagram.cap)}
                {road.pool_cap === 1_000_000
                  ? " (₦1M in all for the league's first 3 months)"
                  : ""}
                . Bought numbers don&apos;t count.
              </p>
              <PotMeter name="Instagram" pot={road.pots.instagram} />
              <PotMeter name="TikTok" pot={road.pots.tiktok} />
            </div>
          )}
          <div className="card p-4">
            <h2 className="font-display text-2xl uppercase">Prizes</h2>
            {!road.pool && (
              <p className="mt-2 text-sm text-muted">
                This Road&apos;s reach builds the cash pool, up to{" "}
                {naira(
                  road.pots
                    ? road.pots.instagram.cap + road.pots.tiktok.cap
                    : (road.pool_cap ?? 1_500_000),
                )}
                .
              </p>
            )}
            <ul className="mt-2 divide-y divide-line text-sm">
              {road.prizes
                .filter((p) => p.cash > 0 || p.dc > 0)
                .map((p) => (
                  <li
                    key={p.key}
                    className="flex items-baseline justify-between gap-3 py-1.5"
                  >
                    <span>{p.label}</span>
                    <span className="text-right">
                      {p.cash > 0 && <b>{naira(p.cash)}</b>}
                      {p.dc > 0 && (
                        <span className="block text-xs text-accent">
                          {p.dc.toLocaleString("en-US")} DC
                        </span>
                      )}
                    </span>
                  </li>
                ))}
            </ul>
            <p className="mt-2 text-xs text-muted">
              Entry is free. A team&apos;s DC is shared by its players who
              played.
            </p>
          </div>
          <div className="card p-4 text-sm">
            <h2 className="font-display text-2xl uppercase">How to score</h2>
            <p className="mt-2 text-muted">
              Play scrims, and post content about The Development League (TDL
              scrims, clips, highlights) on Instagram <b>and</b> TikTok with #
              {road.hashtag} and a TDL tag: the team account{" "}
              {road.posts_per_week.team} times a week, each player{" "}
              {road.posts_per_week.player} times.
            </p>
            {road.window && (
              <p className="mt-2 font-semibold">{windowText(road.window)}</p>
            )}
            <Link href="/account" className="btn btn-primary btn-sm mt-3">
              Add a post
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function PotMeter({ name, pot }: { name: string; pot: Pot }) {
  const [reported, setReported] = useState<Record<number, string>>({});
  async function report(id: number) {
    try {
      await api(`/socials/posts/${id}/report`, {
        method: "POST",
        body: { reason: "Numbers look bought" },
      });
      setReported((r) => ({ ...r, [id]: "Reported. Staff will check it." }));
    } catch (e) {
      setReported((r) => ({
        ...r,
        [id]: e instanceof Error ? e.message : "Sign in to report.",
      }));
    }
  }
  return (
    <div className="mt-4">
      <div className="flex justify-between text-sm">
        <b>{name}</b>
        <b className="text-accent">{naira(pot.naira)}</b>
      </div>
      <div
        className="mt-1 h-2 overflow-hidden rounded-full bg-panel-2"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={pot.cap}
        aria-valuenow={pot.naira}
        aria-label={`${name} pot`}
      >
        <div
          className="h-full bg-accent"
          style={{ width: `${potFill(pot) * 100}%` }}
        />
      </div>
      <p className="mt-1 text-xs text-muted">
        {pot.mode === "reach"
          ? `${pot.points.toLocaleString("en-US")} reach points from ${pot.posts} posts`
          : `No accounts connected yet: ₦1,000 a post (${pot.posts} posts)`}
      </p>
      {pot.top.length > 0 && (
        <ul className="mt-2 space-y-1 text-xs">
          {pot.top.map((p) => (
            <li key={p.id} className="flex items-center gap-2">
              <a
                href={p.url}
                target="_blank"
                rel="noreferrer"
                className="min-w-0 flex-1 truncate"
              >
                {p.owner}
              </a>
              <span className="text-muted">
                {p.points.toLocaleString("en-US")} pts
              </span>
              {reported[p.id] ? (
                <span className="text-muted">{reported[p.id]}</span>
              ) : (
                p.flag === "" && (
                  <button
                    type="button"
                    className="text-muted underline"
                    onClick={() => report(p.id)}
                  >
                    Report
                  </button>
                )
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
