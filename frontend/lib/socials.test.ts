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
