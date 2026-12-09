// Talks to the Django API through this site's own /api path (see next.config.ts), so
// the sign-in cookies stay first-party. Writes carry the CSRF token Django expects.

import { reportApiWrite } from "./analytics";

export class ApiError extends Error {
  constructor(
    public status: number,
    public data: unknown,
  ) {
    super(describe(data) ?? `Request failed (${status})`);
  }
}

const BASE = "/api/v1";

function cookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null;
}

export async function csrfToken(): Promise<string> {
  let token = cookie("csrftoken");
  if (!token) {
    await fetch(`${BASE}/auth/csrf`, { credentials: "same-origin" });
    token = cookie("csrftoken");
  }
  return token ?? "";
}

type Options = { method?: string; body?: unknown; retry?: boolean };

export async function api<T = unknown>(path: string, options: Options = {}): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;
  if (options.body instanceof FormData) {
    body = options.body;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }
  if (method !== "GET") headers["X-CSRFToken"] = await csrfToken();

  const response = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body,
    credentials: "same-origin",
  });
  if (response.status === 401 && options.retry !== false && !path.startsWith("/auth/")) {
    // The access cookie is short-lived: refresh once, then try again.
    const refreshed = await fetch(`${BASE}/auth/refresh`, {
      method: "POST",
      headers: { "X-CSRFToken": await csrfToken() },
      credentials: "same-origin",
    });
    if (refreshed.ok) return api<T>(path, { ...options, retry: false });
  }
  if (response.status !== 401 || options.retry === false || path.startsWith("/auth/")) reportApiWrite(method, path, response.ok);
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, data);
  return data as T;
}

function describe(data: unknown): string | null {
  if (!data || typeof data !== "object") return null;
  const record = data as Record<string, unknown>;
  if (typeof record.detail === "string") return record.detail;
  const first = Object.entries(record)[0];
  if (!first) return null;
  const [field, value] = first;
  const text = Array.isArray(value) ? value.join(" ") : String(value);
  return field === "non_field_errors" ? text : `${field}: ${text}`;
}

// -- API shapes ------------------------------------------------------------------------------

export type Paged<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export type Me = {
  id: number;
  email: string;
  display_name: string;
  /** When they can rename themselves again (once a week), or null if they can now. */
  display_name_next_change: string | null;
  is_super_admin: boolean;
  staff_role: "SUPER_ADMIN" | "STAFF" | "ANALYST" | null;
  features: string[];
  memberships: Membership[];
  /** The league player this account is linked to (by game UID), if any. */
  /** ``photo``: the approved card photo, which is also the profile picture. */
  player: { game_uid: string; display_name: string; photo?: string | null } | null;
  /** A game UID waiting for staff (another account had it). */
  pending_uid_claim: string | null;
  /** Live replays are for league teams: staff, managers, and team players with a linked UID. */
  can_watch_replays: boolean;
  /** Teams whose matches they can watch again (replays and rotations); null means every match
   * (staff, or a team staff allowed to watch all scrims). */
  scrim_team_ids: number[] | null;
  /** "adult", "teen" (13 to 17, guardian agreed) or "" (not asked yet). */
  age_group: "adult" | "teen" | "";
  /** May play Predictions and pay DC entry fees (18+). */
  is_adult: boolean;
  /** Must tell us their age and accept the current Terms before carrying on. */
  needs_consent: boolean;
  /** Off: their visits are counted anonymously (My account > Your data). */
  analytics_named: boolean;
};

/** GET /me/link-uid?uid=: who a game UID is, and what linking to it would do. */
export type UidPreview = {
  game_uid: string;
  player: {
    name: string;
    team: { name: string; tag: string; slug: string } | null;
    role: string | null;
    overall: number | null;
    matches: number;
    last_played: string | null;
  } | null;
  /** Another account has it: linking waits for staff. */
  taken: boolean;
  /** Open predictions that would be refunded (on themselves, their team or a team-mate). */
  voids: { kind: "single" | "multiple"; id: string; title: string; stake: number }[];
  refund: number;
};

type JoinTeamRef = { id: number; name: string; tag: string; slug: string };

/** A player asking to join a team; the team's manager (or staff) answers. */
export type JoinRequest = {
  id: number;
  user_name: string;
  email: string;
  team: JoinTeamRef;
  player: { name: string; game_uid: string; matches_for_team: number; current_team: JoinTeamRef | null } | null;
  /** MANAGER: asking to manage the team (only league staff answer those). */
  role?: Role;
  note: string;
  status: "PENDING" | "ACCEPTED" | "REJECTED" | "CANCELLED";
  voided_bets: number;
  reviewed_by: string | null;
  reviewed_at: string | null;
  created_at: string;
  /** Staff list only: false when nobody manages the team, so staff answer it. */
  team_has_manager?: boolean;
};

/** GET /me/join-team */
export type MyJoin = {
  player: { name: string; game_uid: string } | null;
  on_team: (JoinTeamRef & { role?: Role }) | null;
  suggested: (JoinTeamRef & { matches: number }) | null;
  teams: JoinTeamRef[];
  request: JoinRequest | null;
};

export type UidClaim = { id: number; game_uid: string; player_name: string | null; status: "PENDING" | "APPROVED" | "REJECTED"; switched: boolean; voided_bets: number };

export type Role = "MANAGER" | "PLAYER";

export type Membership = {
  id: number;
  /** status: a team that created itself waits for staff ("PENDING") or was turned down. */
  team: { id: number; name: string; tag: string; slug: string; status?: "PENDING" | "APPROVED" | "REJECTED" };
  role: Role;
  is_active: boolean;
  created_at: string;
};

export type Member = {
  id: number;
  email: string;
  display_name: string;
  game_uid: string | null;
  role: Role;
  is_active: boolean;
  created_at: string;
};

export type Invite = {
  id: number;
  email: string;
  role: Role;
  link: string | null;
  invited_by: string | null;
  expires_at: string;
  accepted_at: string | null;
  revoked_at: string | null;
  is_open: boolean;
  created_at: string;
};

export type InviteInfo = {
  team: { id: number; name: string; tag: string; slug: string };
  email: string;
  role: Role;
  expires_at: string;
  is_open: boolean;
  account_exists: boolean;
};

export type MatchSummary = {
  id: number;
  number: number;
  map: string | null;
  scheduled_at: string | null;
  started_at: string | null;
  played: boolean;
  booyah: { name: string } | null;
  vod_url: string | null;
};

export type MatchDay = {
  id: number;
  number: number;
  title: string;
  date: string | null;
  stage: string;
  group: string | null;
  matches: MatchSummary[];
};

export type TeamRef = {
  id: number;
  name: string;
  tag: string;
  slug: string;
  logo: string | null;
  primary_color: string;
};

export type MapArea = {
  id: number;
  name: string;
  polygon: [number, number][];
  centre_x: number;
  centre_z: number;
  /** SUGGESTED outlines come from guides and only count once staff confirm them. */
  status?: "CONFIRMED" | "SUGGESTED";
  note?: string;
};

export type GameMap = {
  id: number;
  name: string;
  slug: string;
  game_map_id: number | null;
  image: string | null;
  image_width: number | null;
  image_height: number | null;
  transform: import("./coordinates").Transform | null;
  is_calibrated: boolean;
  areas: MapArea[];
  calibration_error?: number | null;
  calibrated_at?: string | null;
  has_default_image?: boolean;
};

export type Zone = {
  stage_index: number;
  state: "STABLE" | "PRE_SHRINK" | "SHRINK";
  game_time_s: number | null;
  outer_x: number;
  outer_z: number;
  outer_radius: number | null;
  inner_x: number;
  inner_z: number;
  inner_radius: number;
};

export type TeamRotation = {
  team: TeamRef;
  placement: number | null;
  status: "AUTO" | "DRAFT" | "CONFIRMED";
  plotted_by: string | null;
  confirmed_at: string | null;
  updated_at: string;
  points: import("./rotation").RotationPoint[];
  /** The team's real path from the replay: segments of [game seconds, x, z]; empty without one. */
  path?: import("./rotation").ReplayPath;
  /** Each player's own path (same format), where they died and when they were knocked. */
  players?: RotationPlayer[];
};

export type RotationPlayer = {
  entity_id: number;
  name: string;
  path: import("./rotation").ReplayPath;
  deaths: [number, number, number][];
  knocks: number[];
};

export type AdminMatch = {
  id: number;
  label: string;
  match_day: number;
  number: number;
  map: string | null;
  scheduled_at: string | null;
  status: string;
  game_match_id: string | null;
  started_at: string | null;
  duration_s: number | null;
  has_results: boolean;
  rotations: { AUTO: number; DRAFT: number; CONFIRMED: number };
};
