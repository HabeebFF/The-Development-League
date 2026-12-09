// Player ratings out of 10, like football apps (``/ratings``, match and match day pages).

import type { TeamRef } from "./api";

export type Band = "red" | "orange" | "green" | "blue" | "gold";

export type MatchRatingRef = { match: number; label: string; session: string; rating: number; band: Band };

export type RatingRow = {
  rank: number;
  player: string;
  player_id: number;
  team: TeamRef | null;
  rating: number;
  band: Band;
  matches: number;
  best: number;
  kills: number;
  knocks: number;
  star?: boolean;
  ratings: MatchRatingRef[];
};

export type RatingBoard = {
  matches: number;
  need: number; // matches a Player of the Day needs
  star: number | null;
  players: RatingRow[];
};

export type DayRatings = RatingBoard & {
  date: string | null;
  previous: string | null;
  next: string | null;
  sessions: { id: number; title: string }[];
  session: number | null;
};

export type RatingPart = { key: string; label: string; count: number; points: number };

export type MatchRatings = {
  match: number;
  base: number;
  players: {
    player: string;
    player_id: number;
    team: TeamRef | null;
    rating: number;
    band: Band;
    kills: number;
    knocks: number;
    placement: number | null;
    parts: RatingPart[];
  }[];
};

export type PlayerRatings = {
  player_id: number;
  name: string;
  days: { date: string; rating: number; band: Band; matches: number }[];
  week: { rating: number; band: Band; matches: number } | null;
  month: { rating: number; band: Band; matches: number } | null;
  all: { rating: number; matches: number } | null;
  /** The last 12 rated matches, oldest first. */
  recent: PlayerMatch[];
  /** Best maps by average rating (two or more matches where possible). */
  maps: { map: string; name: string; played: number; kills_per_match: number; rating: number }[];
};

export type PlayerMatch = {
  match: number;
  label: string;
  map: string | null;
  placement: number | null;
  kills: number;
  damage: number | null;
  rating: number;
};

/** The numbers over a player's recent matches: kills, kills and damage per match, Booyahs.
 * Damage is averaged over the matches that have it (uploads without a replay don't). */
export function recentTotals(recent: PlayerMatch[]) {
  const kills = recent.reduce((n, r) => n + r.kills, 0);
  const withDamage = recent.filter((r) => r.damage != null);
  return {
    matches: recent.length,
    kills,
    kpm: recent.length ? Math.round((kills / recent.length) * 10) / 10 : null,
    damage: withDamage.length ? Math.round(withDamage.reduce((n, r) => n + (r.damage ?? 0), 0) / withDamage.length) : null,
    booyahs: recent.filter((r) => r.placement === 1).length,
  };
}

/** A rating trend bar: gold at 9+, light at 7+, dark below. */
export function trendTone(rating: number): "gold" | "light" | "dark" {
  return rating >= 9 ? "gold" : rating >= 7 ? "light" : "dark";
}

/** Badge colours: red under 6, orange 6s, green 7s, blue 8s, gold 9 and up. */
export const BAND_CLASSES: Record<Band, string> = {
  red: "bg-[#e5484d] text-white",
  orange: "bg-[#f08c2e] text-black",
  green: "bg-[#2fb36b] text-black",
  blue: "bg-[#3b82f6] text-white",
  gold: "bg-[#f6c544] text-black",
};

export type RatingTone = "low" | "mid" | "high" | "elite";

/** Broadcast colours by the number itself: red under 6, amber 6 to 7.4, green 7.5 and up, glowing at 9+. */
export function ratingTone(r: number): RatingTone {
  const x = Math.round(r * 10) / 10;
  if (x >= 9) return "elite";
  if (x >= 7.5) return "high";
  if (x >= 6) return "mid";
  return "low";
}

export const TONE_CLASSES: Record<RatingTone, string> = {
  // Design system rating chips: 9+ solid gold, 7.5+ gold outline, 6 to 7.4 neutral, under 6 red text.
  low: "bg-panel-2 text-hot-text",
  mid: "bg-panel-2 text-text",
  high: "text-accent shadow-[inset_0_0_0_1px_var(--lion)]",
  elite: "bg-accent text-accent-ink",
};

/** Bar fills for rating charts: gold for 9+, deep gold for 7.5+, grey in the middle, red under 6. */
export const TONE_BARS: Record<RatingTone, string> = {
  low: "bg-hot",
  mid: "bg-line",
  high: "bg-lion-deep",
  elite: "bg-accent",
};

/** 7 shows as "7.0", like the football apps. */
export function ratingText(r: number): string {
  return r.toFixed(1);
}

/** The API path for a day (``null`` the latest), optionally one session of it. */
export function ratingsPath(date: string | null, session: number | null = null): string {
  const q = [date ? `date=${date}` : "", session ? `session=${session}` : ""].filter(Boolean).join("&");
  return `/ratings${q ? `?${q}` : ""}`;
}

/** "+0.54" or "-0.20" for one part of a rating. */
export function pointsText(p: number): string {
  return `${p > 0 ? "+" : p < 0 ? "−" : "±"}${Math.abs(p).toFixed(2)}`;
}

/** What a part counted: "3 kills", "Team 2nd", "Alive 84% of the match". */
export function partText(p: RatingPart): string {
  if (p.key === "placement") return p.count === 1 ? "Booyah" : `Team ${ordinalOf(p.count)}`;
  if (p.key === "survival") return `Alive ${Math.round(p.count * 100)}% of the match`;
  if (p.key === "first_down") return p.label;
  return `${p.label}: ${p.count}`;
}

function ordinalOf(n: number): string {
  const tens = n % 100;
  if (tens >= 11 && tens <= 13) return `${n}th`;
  return `${n}${["th", "st", "nd", "rd"][n % 10] ?? "th"}`;
}

/** "1 match", "5 matches". */
export function matchCount(n: number): string {
  return `${n} match${n === 1 ? "" : "es"}`;
}
