// PracHub party link helpers used by the lead detail page. Run: npm test
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  entityTypeLabel,
  matchedOnLabel,
  partyCreateBody,
  readPartyError,
} from "../src/features/crm/leads/partyLink.ts";

function axiosError(status: number, detail: unknown) {
  return { response: { status, data: { detail } } };
}

test("server error codes become readable messages", () => {
  assert.match(readPartyError(axiosError(503, { code: "hub_unavailable", message: "x" })).message, /not reachable/);
  assert.match(readPartyError(axiosError(503, { code: "hub_not_configured" })).message, /not set up/);
  assert.match(readPartyError(axiosError(400, { code: "tenant_not_mapped" })).message, /not mapped/);
  assert.match(readPartyError(axiosError(409, { code: "already_linked" })).message, /Unlink it first/);
  assert.match(readPartyError(axiosError(409, { code: "party_required" })).message, /Link a PracHub party/);
  assert.equal(
    readPartyError(axiosError(409, { code: "party_already_linked", linked_label: "Ravi K (Willfine)" })).message,
    "That party is already linked to Ravi K (Willfine).",
  );
  assert.equal(readPartyError(axiosError(400, { code: "pan_type_mismatch", message: "PAN 4th char" })).message, "PAN 4th char");
  assert.equal(readPartyError(axiosError(422, [{ loc: ["body"], msg: "bad" }])).code, "invalid_input");
  assert.equal(readPartyError(new Error("boom")).code, "network");
});

test("merged party error carries the survivor", () => {
  const e = readPartyError(axiosError(422, { code: "party_merged", survivor_id: "p-1", message: "merged" }));
  assert.equal(e.code, "party_merged");
  assert.equal(e.survivorId, "p-1");
});

test("possible_duplicate candidates are read from PracHub's shape", () => {
  const e = readPartyError(axiosError(409, {
    code: "possible_duplicate",
    candidates: [
      { party: { id: "p-1", display_name: "Willfine", primary_identifier: { type: "PAN", value: "AABCW1234A" } },
        score: 0.9, reasons: ["name_pincode"] },
      { id: "p-2" },
      "junk",
    ],
  }));
  assert.deepEqual(e.candidates, [
    { party_id: "p-1", name: "Willfine", identifier: "AABCW1234A", reasons: ["name_pincode"] },
    { party_id: "p-2", name: "Unnamed party", identifier: "", reasons: [] },
  ]);
});

test("create body leaves blanks out, uppercases identifiers, adds confirm_new only when asked", () => {
  const form = { entity_type: "company", sub_type: "private_limited", legal_name: " Willfine ", pan: "aabcw1234a", cin: "", gstin: " " };
  assert.deepEqual(partyCreateBody(form, false), {
    entity_type: "company", sub_type: "private_limited", legal_name: "Willfine", pan: "AABCW1234A",
  });
  assert.equal(partyCreateBody(form, true).confirm_new, true);
});

test("labels", () => {
  assert.equal(entityTypeLabel("partnership_firm"), "Partnership firm");
  assert.equal(entityTypeLabel("aop"), "aop");
  assert.equal(matchedOnLabel("GSTIN"), "Matched on the organisation's GSTIN");
  assert.equal(matchedOnLabel(null), "");
});
