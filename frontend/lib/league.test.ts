import assert from "node:assert/strict";
import { test } from "node:test";

import { currentSeason, dayName, latestPlayed, mapName, ordinal, overallMovement, formBarHeight, matchCardData, plural, standingsTiles, teamsByRank, teamTag, updatedAt, type StandingRow } from "./league.ts";

const season = (id: number, is_active: boolean) => ({ id, name: `S${id}`, slug: `s${id}`, starts_on: null, ends_on: null, is_active });

test("the active season wins, else the newest", () => {
  assert.equal(currentSeason([season(2, false), season(1, true)])?.id, 1);
  assert.equal(currentSeason([season(2, false), season(1, false)])?.id, 2);
  assert.equal(currentSeason([]), null);
});

test("latest played day skips days with no played match", () => {
  const day = (id: number, played: boolean[], date: string | null = null) => ({ id, number: id, date, matches: played.map((p) => ({ played: p })) });
  const days = [day(1, [true]), day(2, [true, false]), day(3, [false])] as never[];
  assert.equal((latestPlayed(days) as { id: number } | null)?.id, 2);
  // A dated day beats an undated one, whatever the day number.
  const dated = [day(11, [true], "2026-09-28"), day(10, [true])] as never[];
  assert.equal((latestPlayed(dated) as { id: number } | null)?.id, 11);
  assert.equal(latestPlayed([]), null);
});

test("ordinals, day names and map names", () => {
  assert.deepEqual([1, 2, 3, 4, 11, 12, 13, 21, 22, 112].map(ordinal), ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "112th"]);
  assert.equal(dayName({ title: "", number: 12 }), "Day 12");
  assert.equal(dayName({ title: "TDL DAY 12", number: 12 }), "TDL DAY 12");
  assert.equal(mapName("bermuda"), "Bermuda");
  assert.equal(mapName(null), "Unknown map");
  assert.equal(plural(1, "kill"), "1 kill");
  assert.equal(plural(0, "kill"), "0 kills");
});

const row = (id: number, rank: number, total_points: number, matches_played = 5, booyahs = 0, kills = 0): StandingRow => ({
  rank,
  team: { id, name: `T${id}`, tag: `T${id}`, slug: `t${id}`, logo: null, primary_color: "" },
  matches_played,
  booyahs,
  kills,
  placement_points: 0,
  kill_points: kills,
  total_points,
  avg_placement: null,
  last_match_points: null,
  form: [],
});

test("overallMovement compares the table with and without the latest day", () => {
  // Before the latest day: A 100, B 90, C 80. Latest day: C +40, A +5, B +5.
  const overall = [row(3, 1, 120, 10), row(1, 2, 105, 10), row(2, 3, 95, 10)];
  const day = [row(3, 1, 40), row(1, 2, 5), row(2, 3, 5)];
  const m = overallMovement(overall, day);
  assert.equal(m.get(3), 2); // 3rd -> 1st
  assert.equal(m.get(1), -1); // 1st -> 2nd
  assert.equal(m.get(2), -1); // 2nd -> 3rd
});

test("overallMovement: no change is 0, a team new on the latest day is null", () => {
  const overall = [row(1, 1, 50, 10), row(2, 2, 40, 10), row(9, 3, 10, 5)];
  const day = [row(1, 1, 10), row(2, 2, 8), row(9, 3, 10)];
  const m = overallMovement(overall, day);
  assert.equal(m.get(1), 0);
  assert.equal(m.get(2), 0);
  assert.equal(m.get(9), null);
});

test("a team plate shows its tag, or the first letters of its name", () => {
  assert.equal(teamTag({ tag: "slf", name: "SLF Esports" }), "SLF");
  assert.equal(teamTag({ tag: "", name: "V-ENT Esports" }), "VENT");
  assert.equal(teamTag({ tag: null, name: "O33" }), "O33");
});

test("updated time is shown in Lagos time", () => {
  assert.equal(updatedAt("2026-12-06T22:58:00Z"), "Updated 11:58 PM WAT");
  assert.equal(updatedAt(null), null);
  assert.equal(updatedAt("nonsense"), null);
});

test("standings tiles pick the leader, the most kills and the days played", () => {
  const row = (rank: number, name: string, total: number, kills: number) =>
    ({ rank, team: { id: rank, name, tag: "", slug: name, logo: null, primary_color: "" }, total_points: total, kills }) as unknown as StandingRow;
  const t = standingsTiles([row(1, "SLF", 734, 300), row(2, "CLIQ", 697, 412)], 34);
  assert.deepEqual(t.leader, { tag: "SLF", points: 734, gap: 37 });
  assert.deepEqual(t.kills, { kills: 412, team: "CLIQ" });
  assert.equal(t.days, 34);
  assert.deepEqual(standingsTiles([], 0), { leader: null, kills: null, days: 0 });
});

test("a match card shows the top three by placement and the MVP", () => {
  const team = (name: string) => ({ id: 1, name, tag: name.slice(0, 3), slug: name, logo: null, primary_color: "" });
  const player = (name: string, kills: number, is_mvp = false) => ({ display_name: name, kills, is_mvp, damage_dealt: is_mvp ? 1842 : null });
  const res = (placement: number, name: string, players: ReturnType<typeof player>[]) =>
    ({ placement, team: team(name), kills: placement * 2, total_points: 30 - placement, players }) as never;
  const card = matchCardData({ results: [res(3, "NOOBZ", []), res(1, "SLF", [player("RAGNAR", 9, true)]), res(2, "CLIQ", []), res(4, "SCK", [])] });
  assert.deepEqual(card.teams.map((t) => t.name), ["SLF", "CLIQ", "NOOBZ"]);
  assert.deepEqual(card.mvp, { name: "RAGNAR", kills: 9, damage: 1842 });
  assert.equal(matchCardData({ results: [] }).mvp, null);
});

test("teams page: ranked teams first in table order, then the rest by name, with search", () => {
  const t = (id: number, name: string, tag = "") => ({ id, name, tag });
  const teams = [t(1, "Zeta"), t(2, "Alpha"), t(3, "SLF Esports", "SLF"), t(4, "Beta")];
  const table = [{ rank: 1, team: { id: 3 } }, { rank: 2, team: { id: 1 } }] as unknown as StandingRow[];
  assert.deepEqual(teamsByRank(teams, table).map((r) => r.team.id), [3, 1, 2, 4]);
  assert.deepEqual(teamsByRank(teams, table, "s l f").map((r) => r.team.id), [3]);
  assert.equal(teamsByRank(teams, table)[2].row, null);
});

test("form bars: Booyah full height, lower places shorter, never below a stub", () => {
  assert.equal(formBarHeight(1), 100);
  assert.equal(formBarHeight(4), 76);
  assert.equal(formBarHeight(12), 16);
  assert.equal(formBarHeight(30), 16);
});
