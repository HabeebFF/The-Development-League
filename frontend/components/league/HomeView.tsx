"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import type { MatchDay, Paged } from "@/lib/api";
import { currentSeason, dayName, playedNewestFirst, rows, shortDate, teamTag, type Season, type Standings, type StandingRow } from "@/lib/league";
import { periodLabel, type Awards } from "@/lib/awards";
import { seasonWeek } from "@/lib/home";
import { clock, countdown, mapLine, nextSession, nightName, type Nights } from "@/lib/scrims";
import { killsLabel, killsPath, type KillList } from "@/lib/kills";
import type { DayRatings } from "@/lib/ratings";
import { useApi } from "@/lib/useApi";
import { useAuth } from "@/components/Auth";
import { useCountUp } from "@/lib/useCountUp";
import EmptyState from "@/components/ui/EmptyState";
import MatchCard from "@/components/ui/MatchCard";
import PlayerAvatar from "@/components/ui/PlayerAvatar";
import SectionHeader from "@/components/ui/SectionHeader";
import TrophyCard from "@/components/ui/TrophyCard";

import ScrimLobby from "@/components/scrims/ScrimLobby";

import CardCountdown from "./CardCountdown";
import DcKingSpotlight from "../dc/DcKingSpotlight";
import Shoutouts from "../dc/Shoutouts";

import FanZone from "./FanZone";
import { Skeleton, SkeletonRows } from "./Loading";
import MatchDayCard from "./MatchDayCard";
import MatchResultCard from "./MatchResultCard";
import TournamentBanner from "./TournamentBanner";
import WeekStars from "./WeekStars";
import RatingBadge from "./RatingBadge";
import { TeamMark } from "./TeamBadge";

/** A number that counts up when it scrolls in. */
function Count({ value }: { value: number }) {
  const [ref, shown] = useCountUp(value);
  return <span ref={ref}>{shown}</span>;
}

/** The front page (Figma "Home"): the latest day's recap, what's next, the top three, the latest
 * results, Team of the Week, the week's top fraggers, then tonight's lobby, the fan zone and awards. */
export default function HomeView() {
  const canWatch = !!useAuth().me?.can_watch_replays; // replays are for league teams
  const seasons = useApi<Paged<Season>>("/seasons?page_size=100");
  const season = seasons.data ? currentSeason(rows(seasons.data)) : null;
  const slug = season ? encodeURIComponent(season.slug) : null;
  const days = useApi<Paged<MatchDay>>(slug && `/match-days?season=${slug}&page_size=100`);
  const upcoming = useApi<Paged<MatchDay>>(slug && `/seasons/${slug}/fixtures?upcoming=true&page_size=3`);

  const played = days.data ? playedNewestFirst(rows(days.data)) : [];
  const latest = played[0] ?? null;
  // The recap is the latest match day's table; the side table is the season's running total.
  const dayTable = useApi<Standings>(slug && latest && `/seasons/${slug}/standings?match_day=${latest.id}`);
  const overall = useApi<Standings>(slug && latest && `/seasons/${slug}/standings`);
  const next = upcoming.data ? rows(upcoming.data).filter((d) => d.id !== latest?.id) : [];
  const recent = played
    .flatMap((d) => d.matches.filter((m) => m.played).map((m) => ({ ...m, day: d })))
    .sort((a, b) => (b.started_at ?? "").localeCompare(a.started_at ?? ""));
  const replays = recent.slice(0, 4);
  const results = recent.slice(0, 4);
  const loadingDays = !!season && !days.data && !days.error;
  const week = season && latest ? seasonWeek(season.starts_on, latest.date) : null;
  const winner = dayTable.data?.rows[0] ?? null;
  const runnerUp = dayTable.data?.rows[1] ?? null;

  return (
    <>
      <section className="mx-auto grid max-w-7xl gap-0.5 px-0 sm:px-4 sm:pt-8 lg:grid-cols-[minmax(0,1fr)_334px] lg:gap-5">
        {/* The recap: who took the latest day. */}
        <div className="hatch relative flex min-h-[340px] flex-col justify-end px-4 pt-16 pb-8 sm:min-h-[460px] sm:px-10 sm:pb-10">
          <p className="kicker">
            {latest
              ? [dayName(latest), "Recap"].join(" · ")
              : [season?.name ?? "Free Fire esports", week ? `Week ${week}` : null].filter(Boolean).join(" · ")}
          </p>
          <h1 className="mt-2 font-display text-[52px] leading-[0.88] font-black uppercase sm:text-[clamp(4rem,8vw,7.5rem)]">
            {winner && latest ? (
              <>
                {winner.team.name} take
                <br />
                {dayName(latest)}
              </>
            ) : (
              <>
                The Development
                <br />
                <span className="text-accent">League</span>
              </>
            )}
          </h1>
          <p className="mt-4 max-w-md text-[15px] leading-relaxed text-text-2 sm:text-base">
            {winner && latest
              ? recapLine(winner, runnerUp)
              : "Free Fire's proving ground. 8PM and 10PM scrims, the full table, every result, each player's kills and rating, and every match again as a 2D replay."}
          </p>
          <TournamentBanner />
          <div className="mt-6 flex flex-wrap gap-2.5">
            <Link href={latest ? `/results/${latest.id}` : "/results"} className="btn btn-primary">
              Match centre
            </Link>
            <Link href={recent[0] ? `/matches/${recent[0].id}/rotations` : "/standings"} className="btn btn-outline">
              {recent[0] ? "Watch rotations" : "View standings"}
            </Link>
          </div>
        </div>

        <div className="flex flex-col gap-0.5 lg:gap-5">
          <NextUp />
          <TopThree table={overall.data} error={overall.error} loading={!!latest && !overall.data} />
        </div>
      </section>

      <div className="mx-auto max-w-7xl space-y-16 px-4 py-12 sm:space-y-24 sm:py-16">
        {seasons.error && <p className="text-bad">{seasons.error}</p>}
        {seasons.data && !season && (
          <EmptyState title="Season loading up">The first season hasn&apos;t started yet. The table and results appear here once it does.</EmptyState>
        )}
        {!seasons.data && !seasons.error && <SkeletonRows count={4} className="h-16" />}

        {season && (
          <section>
            {latest && <p className="kicker mb-1">{[dayName(latest), latest.date ? shortDate(latest.date) : null].filter(Boolean).join(" · ")}</p>}
            <SectionHeader title="Latest results" href="/results" link="All results" />
            {results.length ? (
              <div className="-mx-4 flex snap-x snap-mandatory gap-3 overflow-x-auto px-4 pb-2 [scrollbar-width:none] lg:mx-0 lg:grid lg:grid-cols-4 lg:overflow-visible lg:px-0">
                {results.map((m) => (
                  <MatchResultCard
                    key={m.id}
                    match={m}
                    label={`${dayName(m.day)} · Match ${m.number}`}
                    className="w-[300px] shrink-0 snap-start lg:w-auto"
                  />
                ))}
              </div>
            ) : loadingDays ? (
              <div className="flex gap-3 overflow-hidden">
                {[0, 1, 2].map((i) => (
                  <Skeleton key={i} className="h-56 w-[300px] shrink-0" />
                ))}
              </div>
            ) : (
              <EmptyState title="No results yet">Match cards appear here as soon as staff upload tonight&apos;s logs.</EmptyState>
            )}
          </section>
        )}

        <section className="grid items-center gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <div>
            <p className="kicker">New cards every Saturday</p>
            <h2 className="mt-2 font-display text-[44px] leading-[0.88] font-black sm:text-[88px]">
              Team of
              <br />
              the week
            </h2>
            <p className="mt-4 max-w-sm text-[15px] leading-relaxed text-text-2">
              Cards picked by rating across every scrim this week, revealed Saturday 00:00 WAT.
            </p>
            <Link href="/cards" className="btn btn-primary mt-6">
              Open the reveal
            </Link>
          </div>
          <div className="min-w-0">
            <CardCountdown />
            <WeekStars />
          </div>
        </section>

        {season && (
          <section className="grid gap-12 lg:grid-cols-[minmax(0,7fr)_minmax(0,4fr)] lg:gap-20">
            <TopFraggers />
            <PlayerOfTheDay />
          </section>
        )}

        <div id="lobby" className="scroll-mt-24">
          <ScrimLobby />
        </div>

        <DcKingSpotlight />

        <Shoutouts />

        <FanZone />

        {season && <WeekAwards />}

        {next.length > 0 && (
          <section>
            <SectionHeader title="Upcoming fixtures" />
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {next.map((d) => (
                <MatchDayCard key={d.id} day={d} link={false} />
              ))}
            </div>
          </section>
        )}

        {replays.length > 0 && (
          <section>
            <SectionHeader title="Watch replays" href={`/matches/${replays[0].id}/replay`} link={canWatch ? "Latest 2D replay" : "2D replays · teams only"} />
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {replays.map((m) => (
                <MatchCard
                  key={m.id}
                  href={m.vod_url || `/matches/${m.id}/replay`}
                  map={m.map}
                  label={`Match ${m.number}`}
                  booyah={m.booyah?.name}
                  footer={m.vod_url ? "Watch video" : canWatch ? "2D replay" : "2D replay · teams only"}
                />
              ))}
            </div>
          </section>
        )}
      </div>
    </>
  );
}

/** One line under the recap headline: the winner's Booyahs, kills and margin. */
function recapLine(w: StandingRow, second: StandingRow | null): string {
  const booyahs = w.booyahs === 1 ? "One Booyah" : w.booyahs ? `${w.booyahs} Booyahs` : "No Booyah";
  const gap = second ? w.total_points - second.total_points : null;
  const margin = gap ? `, ${gap} point${gap === 1 ? "" : "s"} clear of ${second!.team.name}` : "";
  return `${booyahs}, ${w.kills} kills and ${w.total_points} points on the day${margin}.`;
}

/** "Next up": the next scrim session, a live countdown to it, and the way into Predict. */
function NextUp() {
  const { site } = useAuth();
  const lobby = useApi<Nights>("/scrims/tonight");
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const t = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(t);
  }, []);
  const s = lobby.data ? nextSession(lobby.data.nights ?? [], now) : null;
  if (!s) return null;
  const left = countdown(s.starts_at, now);
  const maps = mapLine(s);
  const closes = clock(new Date(new Date(s.starts_at).getTime() - 60_000).toISOString());
  return (
    <div className="card-rule bg-panel px-4 py-5 sm:px-5">
      <p className="kicker">Next up · {nightName(s.date)}</p>
      <p className="mt-2 font-display text-[34px] leading-none font-black">{s.session}</p>
      <p className="mt-3 flex items-baseline gap-2 font-display font-black tabular-nums" aria-label={`Starts in ${left.h} hours ${left.m} minutes`}>
        {(["h", "m", "s"] as const).map((k) => (
          <span key={k} className={`text-[56px] leading-none ${k === "s" ? "text-muted" : ""}`}>
            {left[k]}
            <span className="ml-0.5 align-baseline font-sans text-[11px] font-medium text-muted uppercase">{k}</span>
          </span>
        ))}
      </p>
      <p className="mt-3 text-[13px] leading-relaxed text-muted">
        {[`${s.playing.length} teams`, maps.length ? `${maps.length} maps · ${maps.map((m) => m.replace(/^M\d+\s*/, "")).join(", ")}` : null, site.predictions ? `Picks close ${closes} WAT` : null]
          .filter(Boolean)
          .join(" · ")}
      </p>
      <div className="mt-5 grid grid-cols-[1fr_auto] gap-2.5">
        {site.predictions ? (
          <Link href="/predict" className="btn btn-primary">
            Predict {s.session}
          </Link>
        ) : (
          <span />
        )}
        <a href="#lobby" className="btn btn-outline">
          Lobby
        </a>
      </div>
    </div>
  );
}

/** The season's top three, in a small table beside the recap. */
function TopThree({ table, error, loading }: { table: Standings | null; error: string | null; loading: boolean }) {
  const top = table?.rows.slice(0, 3) ?? [];
  if (!top.length && !loading) return error ? <p className="px-4 text-bad">{error}</p> : null;
  return (
    <div className="bg-panel px-4 py-5 sm:px-5">
      <div className="flex items-center justify-between">
        <p className="kicker text-muted">Overall · Top 3</p>
        <Link href="/standings" className="text-[13px] font-semibold text-accent hover:text-accent-hot">
          Table &rarr;
        </Link>
      </div>
      {top.length ? (
        <ol className="mt-2">
          {top.map((r) => (
            <li key={r.team.id} className="flex min-h-12 items-center gap-3 border-b border-line-soft last:border-0">
              <span className={`w-9 font-display text-[28px] leading-none font-black tabular-nums ${r.rank === 1 ? "text-accent" : ""}`}>
                {String(r.rank).padStart(2, "0")}
              </span>
              <TeamMark team={r.team} lead={r.rank === 1} />
              <Link href={`/teams/${r.team.slug}`} className="min-w-0 flex-1 truncate text-[15px] font-semibold hover:text-accent">
                {r.team.name}
              </Link>
              <span className="text-[17px] font-bold tabular-nums">
                <Count value={r.total_points} />
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <SkeletonRows count={3} className="mt-3 h-10" />
      )}
    </div>
  );
}

/** This week's top fraggers as a table: rank, player, team, matches, HS% and kills. */
function TopFraggers() {
  const kills = useApi<KillList>(killsPath("week", null));
  const top = kills.data?.players.filter((p) => p.kills > 0).slice(0, 6) ?? [];
  return (
    <div>
      <p className="kicker mb-1">{kills.data ? killsLabel(kills.data) : "This week"}</p>
      <SectionHeader title="Top fraggers" href="/kills" link="Kills" />
      {!kills.data ? (
        kills.error ? <p className="text-bad">{kills.error}</p> : <SkeletonRows count={5} className="h-12" />
      ) : top.length === 0 ? (
        <EmptyState title="No kills yet this week">The first scrim of the week puts someone here.</EmptyState>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th className="w-10 text-left">#</th>
              <th className="text-left">Player</th>
              <th className="hidden text-right sm:table-cell">Matches</th>
              <th className="hidden text-right sm:table-cell">HS%</th>
              <th className="text-right">Kills</th>
            </tr>
          </thead>
          <tbody>
            {top.map((p) => (
              <tr key={p.player_id}>
                <td>
                  <span className={`font-display text-2xl font-black ${p.rank === 1 ? "text-accent" : ""}`}>{p.rank}</span>
                </td>
                <td>
                  <span className="flex min-w-0 items-center gap-3">
                    <PlayerAvatar name={p.player} size="sm" />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-semibold">{p.player}</span>
                      {p.team && <span className="block truncate text-xs text-muted sm:hidden">{p.team.name}</span>}
                    </span>
                    {p.team && <span className="tag tag-neutral hidden sm:inline-flex">{teamTag(p.team)}</span>}
                  </span>
                </td>
                <td className="hidden text-right text-muted sm:table-cell">{p.matches}</td>
                <td className="hidden text-right text-muted sm:table-cell">{p.hs_pct != null ? `${Math.round(p.hs_pct)}%` : "–"}</td>
                <td className="text-right text-[17px] font-bold">{p.kills}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

/** The latest day's best-rated player. */
function PlayerOfTheDay() {
  const ratings = useApi<DayRatings>("/ratings");
  const star = ratings.data?.players.find((p) => p.player_id === ratings.data?.star);
  if (!star) return null;
  return (
    <div>
      <p className="kicker mb-1">{ratings.data?.date ? shortDate(ratings.data.date) : "Latest day"}</p>
      <SectionHeader title="Player of the day" href="/ratings" link="Ratings" />
      <Link href="/ratings" className="card card-hover flex items-center gap-4 p-5">
        <PlayerAvatar name={star.player} size="lg" />
        <span className="min-w-0 flex-1">
          <span className="block truncate font-display text-[28px] font-black">{star.player}</span>
          <span className="block truncate text-[13px] text-muted">{star.team?.name ?? "No team"}</span>
        </span>
        <RatingBadge rating={star.rating} band={star.band} size="lg" />
      </Link>
    </div>
  );
}

/** This week's award winners as a trophy case, linking to the Awards page. */
function WeekAwards() {
  const awards = useApi<Awards>("/awards?period=week");
  if (!awards.data || awards.data.matches === 0) return null;
  return (
    <section>
      <SectionHeader title="Awards of the week" href="/awards" link="All awards" />
      <p className="-mt-3 mb-5 text-sm text-muted">{periodLabel(awards.data)}</p>
      <div className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {awards.data.awards.map((a) => (
          <TrophyCard key={a.key} award={a} />
        ))}
      </div>
    </section>
  );
}
