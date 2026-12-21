/** Staff > Partners: organisations (e.g. AFC) that read TDL data with an API key. */

export type PartnerLevel = "RESULTS" | "FULL";
export type PartnerState = "active" | "paused" | "expired" | "revoked";

export type Partner = {
  id: number;
  name: string;
  contact_email: string;
  level: PartnerLevel;
  tournaments: string[];
  active: boolean;
  expires_on: string | null;
  note: string;
  key_hint: string;
  state: PartnerState;
  created_at: string;
  rotated_at: string | null;
  revoked_at: string | null;
  last_used_at: string | null;
  calls_today: number;
  calls_this_hour: number;
};

export type PartnersList = {
  calls_per_hour: number;
  tournaments: { slug: string; name: string }[];
  partners: Partner[];
};

export type PartnerUsage = {
  partner: Partner;
  days: { day: string; calls: number; cost: number }[];
  recent: { at: string; path: string; status: number; cost: number }[];
};

export const LEVELS: Record<PartnerLevel, { name: string; text: string }> = {
  RESULTS: {
    name: "Results",
    text: "Schedules, scrim lobbies, results, standings, team and player stats, tournaments, awards.",
  },
  FULL: {
    name: "Full",
    text: "Results plus every match's kill feed, zones, drops and rotations, and player movement.",
  },
};

export function stateText(state: PartnerState): string {
  return {
    active: "Working",
    paused: "Paused",
    expired: "Expired",
    revoked: "Revoked",
  }[state];
}

/** The partner API's address on the site the page is served from. */
export function partnerBase(origin: string): string {
  return `${origin.replace(/\/$/, "")}/api/partner/v1/`;
}
