// Run: npm test (node --test with built-in TypeScript type stripping).
import assert from "node:assert/strict";
import { test } from "node:test";
import { fyEndLabel, fyOfAy, sec } from "./years.ts";

test("fyEndLabel gives 31 March of the year after the FY start", () => {
  assert.equal(fyEndLabel("2025-26"), "31 Mar 2026");
  assert.equal(fyEndLabel("2026-27"), "31 Mar 2027");
});

test("sec adds the Income-tax Act, 2025 number only when the year's rate set has one", () => {
  const ita2025 = { "111A": "196", "112A": "198" };
  assert.equal(sec("111A", ita2025), "111A / s.196");
  assert.equal(sec("80C", ita2025), "80C");
  assert.equal(sec("111A", {}), "111A");
  assert.equal(sec("111A", undefined), "111A");
});

test("fyOfAy gives the year before the assessment year, across a century turn too", () => {
  assert.equal(fyOfAy("2026-27"), "2025-26");
  assert.equal(fyOfAy("2000-01"), "1999-00");
});
