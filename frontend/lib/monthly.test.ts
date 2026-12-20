import assert from "node:assert/strict";
import { test } from "node:test";

import { gateText, naira, poolText, weekText } from "./monthly.ts";

const road = { starts_on: "2027-01-04", ends_on: "2027-01-31", weeks: ["2027-01-04", "2027-01-11", "2027-01-18", "2027-01-25"] };

test("where the Road is", () => {
  assert.equal(weekText(road, "2027-01-01"), "Starts Mon 4 Jan");
  assert.equal(weekText(road, "2027-01-04"), "Week 1 of 4");
  assert.equal(weekText(road, "2027-01-20"), "Week 3 of 4");
  assert.equal(weekText(road, "2027-02-01"), "Finished");
});

test("gates in words", () => {
  const rules = { min_matches: 6, posts_per_week: { team: 3, player: 2 } };
  assert.equal(gateText({ gates: { roster: true, matches: true, posts: true, not_suspended: true } }, rules), "");
  assert.equal(
    gateText({ gates: { roster: true, matches: false, posts: false, not_suspended: true } }, rules),
    "needs 6 scrim matches · team missed its 3 posts too often",
  );
});

test("money", () => {
  assert.equal(naira(1000000), "₦1,000,000");
  assert.equal(poolText(null), "Built from reach");
});

test("how far from the prediction race", async () => {
  const { toEnter, percent } = await import("./monthly.ts");
  const rules = { min_picks: 30, min_nights: 8 };
  assert.equal(toEnter({ picks: 24, nights: 7 }, rules), "6 more picks and 1 more night to enter the race");
  assert.equal(toEnter({ picks: 30, nights: 8 }, rules), "");
  assert.equal(percent(0.7432), "74.3%");
});

test("pots and fair play", async () => {
  const { potFill, gateText } = await import("./monthly.ts");
  assert.equal(potFill({ naira: 375000, cap: 750000 }), 0.5);
  assert.equal(potFill({ naira: 900000, cap: 750000 }), 1);
  const rules = { min_matches: 6, posts_per_week: { team: 3, player: 2 } };
  assert.equal(gateText({ gates: { roster: true, matches: true, posts: true, not_suspended: true, fair_play: false } }, rules), "bought numbers on 2+ posts");
});
