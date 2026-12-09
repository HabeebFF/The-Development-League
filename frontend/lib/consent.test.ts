import assert from "node:assert/strict";
import { test } from "node:test";

import { consentFrom } from "./consent.ts";

test("reads the consent answers from a form", () => {
  const f = new FormData();
  f.set("age_group", "teen");
  f.set("accept_terms", "on");
  assert.deepEqual(consentFrom(f), { age_group: "teen", accept_terms: true, guardian_ok: false });
  f.set("guardian_ok", "on");
  assert.equal(consentFrom(f).guardian_ok, true);
  assert.deepEqual(consentFrom(new FormData()), { age_group: "", accept_terms: false, guardian_ok: false });
});
