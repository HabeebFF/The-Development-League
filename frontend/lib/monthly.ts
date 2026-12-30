// The ₦1M monthly tournament: the Road (4 weeks of scrims + posts) that picks the seeds.

export type RoadRow = {
  team: { id: number; name: string; slug: string; tag: string };
  matches: number;
  kills: number;
  average: number;
  results: number;
  team_posts: number;
  team_score: number;
  player_posts: number;
  player_score: number;
  all_posts: number;
  weeks_met: number;
  gates: {
    roster: boolean;
    matches: boolean;
    posts: boolean;
    not_suspended: boolean;
    fair_play?: boolean;
  };
  fake_posts?: number;
  eligible: boolean;
  score: number;
  rank: number | null;
  seed: boolean;
};

export type Pot = {
  platform: "IG" | "TT";
  mode: "reach" | "posts";
  posts: number;
  points: number;
  naira: number;
  cap: number;
  top: {
    id: number;
    url: string;
    owner: string;
    points: number;
    flag: string;
  }[];
};

/** How full a pot is, 0 to 1. */
export const potFill = (p: Pick<Pot, "naira" | "cap">) =>
  p.cap ? Math.min(1, p.naira / p.cap) : 0;

export type PrizeLine = {
  key: string;
  label: string;
  cash: number;
  dc: number;
};

export type Road = {
  name: string;
  slug: string;
  starts_on: string;
  ends_on: string;
  weeks: string[];
  weights: { results: number; team_posts: number; player_posts: number };
  best_players: number;
  min_matches: number;
  seeds: number;
  missed_weeks_allowed: number;
  posts_per_week: { team: number; player: number };
  hashtag: string;
  tdl_handles: { instagram: string; tiktok: string };
  pool: number | null;
  pool_fixed?: boolean;
  pool_cap?: number | null;
  window?: { from: string; until: string; counts_until: string };
  pots?: { instagram: Pot; tiktok: Pot };
  prizes: PrizeLine[];
  content_prize: number | null;
  content_cash_paid: boolean;
  best_content: { id: number; name: string; slug: string } | null;
  tournament: { name: string; slug: string } | null;
  seeded_at: string | null;
  table: RoadRow[];
};

export type MonthlyPage = {
  road: Road | null;
  roads: { name: string; slug: string; starts_on: string }[];
};

export const naira = (n: number) => `₦${n.toLocaleString("en-US")}`;

/** "Week 2 of 4", "Starts Mon 4 Jan", or "Finished". */
export function weekText(
  road: Pick<Road, "weeks" | "starts_on" | "ends_on">,
  today: string,
): string {
  if (today < road.starts_on) {
    const d = new Date(`${road.starts_on}T12:00:00Z`);
    return `Starts ${d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" })}`;
  }
  if (today > road.ends_on) return "Finished";
  const i = road.weeks.filter((w) => w <= today).length;
  return `Week ${i} of ${road.weeks.length}`;
}

/** Why a team can't be a seed, in a few words ("" when it can). */
export function gateText(
  row: Pick<RoadRow, "gates">,
  road: Pick<Road, "min_matches" | "posts_per_week">,
): string {
  const g = row.gates;
  const out: string[] = [];
  if (!g.not_suspended) out.push("suspended");
  if (!g.roster) out.push("needs 4 players");
  if (!g.matches) out.push(`needs ${road.min_matches} scrim matches`);
  if (!g.posts)
    out.push(`team missed its ${road.posts_per_week.team} posts too often`);
  if (g.fair_play === false) out.push("bought numbers on 2+ posts");
  return out.join(" · ");
}

/** The pool line: a fixed pool, or built from reach. */
export const poolText = (pool: number | null) =>
  pool ? naira(pool) : "Built from reach";

// -- The ₦100k prediction prize -----------------------------------------------------------

export type PrizeRow = {
  rank: number | null;
  name: string;
  picks: number;
  won: number;
  nights: number;
  accuracy: number;
  in_race: boolean;
  fan: boolean;
  user_id?: number;
};

export type PredictionPrize = {
  prize: {
    month: string;
    amount: number;
    min_picks: number;
    min_nights: number;
    min_odds: string;
    winner: string | null;
    confirmed_at: string | null;
    paid_at: string | null;
  };
  racing: PrizeRow[];
  me:
    | (Partial<PrizeRow> & {
        picks: number;
        nights: number;
        accuracy: number;
        fan: boolean;
      })
    | null;
};

export const percent = (x: number) => `${(x * 100).toFixed(1)}%`;

/** "6 more picks and 1 more night to enter the race", or "" once in. */
export function toEnter(
  me: { picks: number; nights: number },
  prize: { min_picks: number; min_nights: number },
): string {
  const picks = Math.max(0, prize.min_picks - me.picks);
  const nights = Math.max(0, prize.min_nights - me.nights);
  if (!picks && !nights) return "";
  const parts = [
    picks && `${picks} more pick${picks === 1 ? "" : "s"}`,
    nights && `${nights} more night${nights === 1 ? "" : "s"}`,
  ].filter(Boolean);
  return `${parts.join(" and ")} to enter the race`;
}
