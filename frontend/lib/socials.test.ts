import assert from "node:assert/strict";
import { test } from "node:test";

import { captionRule, postsText, statusText, weekLabel } from "./socials.ts";

test("week labels run Monday to Sunday", () => {
  assert.equal(weekLabel("2027-01-11"), "Mon 11 – Sun 17 Jan");
  assert.equal(weekLabel("2027-01-25"), "Mon 25 – Sun 31 Jan");
});

test("post status words", () => {
  assert.equal(statusText({ status: "APPROVED", checked_by: "SITE", reason: "" }), "Approved · checked automatically");
  assert.equal(statusText({ status: "PENDING", checked_by: "", reason: "" }), "Checking · staff look");
  assert.equal(statusText({ status: "REJECTED", checked_by: "STAFF", reason: "No tag" }), "Rejected · No tag");
});

test("half posts and the caption rule", () => {
  assert.equal(postsText(1.5), "1.5");
  assert.equal(postsText(3), "3");
  const base = { hashtag: "thedevelopmentleague", team_posts_per_week: 3, player_posts_per_week: 2 };
  assert.equal(captionRule({ ...base, instagram_handle: "", tiktok_handle: "" }), "#thedevelopmentleague and tag TDL");
  assert.equal(
    captionRule({ ...base, instagram_handle: "tdl.ig", tiktok_handle: "tdl.tt" }),
    "#thedevelopmentleague and tag @tdl.ig on Instagram, @tdl.tt on TikTok",
  );
});

test("posting window in words", async () => {
  const { windowText } = await import("./socials.ts");
  assert.equal(
    windowText({ from: "2027-01-12", until: "2027-01-31", counts_until: "2027-02-03" }),
    "Only posts made Tue 12 Jan to Sun 31 Jan count. Their views and likes count until Wed 3 Feb.",
  );
});

test("connect line and flags", async () => {
  const { connectText, flagText } = await import("./socials.ts");
  assert.equal(connectText({ connected: false, last_sync_at: null, sync_error: "" }), "Not connected: paste your post links below.");
  const now = Date.parse("2027-01-11T12:00:00Z");
  assert.equal(connectText({ connected: true, last_sync_at: "2027-01-11T05:00:00Z", sync_error: "" }, now), "Connected · posts read 7h ago");
  assert.match(connectText({ connected: true, last_sync_at: null, sync_error: "401" }), /failed/);
  assert.equal(flagText({ flag: "FAKE", flag_reason: "" }), "Bought numbers: doesn't count");
  assert.equal(flagText({ flag: "", flag_reason: "" }), "");
});
