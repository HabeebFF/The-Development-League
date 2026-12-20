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
