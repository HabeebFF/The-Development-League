import assert from "node:assert/strict";
import { test } from "node:test";

import { partnerBase, stateText } from "./partners.ts";

test("builds the partner API address", () => {
  assert.equal(
    partnerBase("https://thedevelopmentleague.com/"),
    "https://thedevelopmentleague.com/api/partner/v1/",
  );
});

test("names each key state", () => {
  assert.equal(stateText("paused"), "Paused");
  assert.equal(stateText("revoked"), "Revoked");
});
