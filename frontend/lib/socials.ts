// Socials: teams' and players' Instagram and TikTok posts for the monthly tournament.

export type Handle = { id: number; platform: "IG" | "TT"; handle: string; locked: boolean };

export type SocialPost = {
  id: number;
  platform: "IG" | "TT";
  url: string;
  week: string;
  posted_at: string | null;
  caption: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | "REMOVED";
  checked_by: "" | "SITE" | "STAFF";
  reason: string;
  handle: string;
  owner: string;
  owner_kind: "team" | "player";
  team: string | null;
  created_at: string;
};

export type WeekProgress = { week: string; instagram: number; tiktok: number; posts: number; target: number; met: boolean };

export type OwnerBlock = {
  kind: "team" | "player";
  id: number;
  name: string;
  slug: string | null;
  handles: { instagram: Handle | null; tiktok: Handle | null };
  weeks: WeekProgress[];
  posts: SocialPost[];
};

export type SocialSettings = {
  hashtag: string;
  instagram_handle: string;
  tiktok_handle: string;
  team_posts_per_week: number;
  player_posts_per_week: number;
};

export type MySocials = {
  settings: SocialSettings;
  open_weeks: string[];
  me: OwnerBlock | null;
  team: OwnerBlock | null;
  can_edit_team: boolean;
};

export type StaffQueue = {
  settings: SocialSettings;
  counts: { waiting: number; instagram: number; tiktok: number };
  results: SocialPost[];
};

export const platformName = (p: "IG" | "TT") => (p === "IG" ? "Instagram" : "TikTok");

/** "Mon 11 – Sun 17 Jan" for the week starting on a Monday (YYYY-MM-DD). */
export function weekLabel(monday: string): string {
  const start = new Date(`${monday}T12:00:00Z`);
  const end = new Date(start.getTime() + 6 * 86400000);
  const day = (d: Date) => d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", timeZone: "UTC" });
  const month = end.toLocaleDateString("en-GB", { month: "short", timeZone: "UTC" });
  return `${day(start)} – ${day(end)} ${month}`;
}

export function statusText(p: Pick<SocialPost, "status" | "checked_by" | "reason">): string {
  if (p.status === "APPROVED") return p.checked_by === "SITE" ? "Approved · checked automatically" : "Approved";
  if (p.status === "PENDING") return "Checking · staff look";
  if (p.status === "REMOVED") return "Deleted from the platform";
  return p.reason ? `Rejected · ${p.reason}` : "Rejected";
}

/** Half posts read as "1.5", whole ones as "2". */
export const postsText = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(1));

/** What a post's caption needs, e.g. "#thedevelopmentleague and tag @tdl (Instagram) / @tdl (TikTok)". */
export function captionRule(s: SocialSettings): string {
  const tags = [
    s.instagram_handle && `@${s.instagram_handle} on Instagram`,
    s.tiktok_handle && `@${s.tiktok_handle} on TikTok`,
  ].filter(Boolean);
  return `#${s.hashtag}${tags.length ? ` and tag ${tags.join(", ")}` : " and tag TDL"}`;
}
