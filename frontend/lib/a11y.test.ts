import assert from "node:assert/strict";
import { test } from "node:test";

import { rowKey } from "./a11y.ts";

test("Enter and Space act on a row, other keys don't", () => {
  let n = 0;
  let stopped = 0;
  const key = (k: string) => ({ key: k, preventDefault: () => stopped++ }) as never;
  rowKey(key("Enter"), () => n++);
  rowKey(key(" "), () => n++);
  rowKey(key("Tab"), () => n++);
  assert.equal(n, 2);
  assert.equal(stopped, 2);
});
