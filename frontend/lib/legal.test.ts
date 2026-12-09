import assert from "node:assert/strict";
import { test } from "node:test";

import { isOpenPath } from "./home.ts";
import { LEGAL, LEGAL_LINKS } from "./legal.ts";

test("every legal page opens without an account", () => {
  for (const l of LEGAL_LINKS) assert.ok(isOpenPath(l.href), l.href);
});

test("legal links are unique and contact details are set", () => {
  assert.equal(new Set(LEGAL_LINKS.map((l) => l.href)).size, LEGAL_LINKS.length);
  assert.match(LEGAL.email, /@/);
  assert.match(LEGAL.privacyEmail, /@/);
  assert.ok(LEGAL.operator.length > 0);
});
