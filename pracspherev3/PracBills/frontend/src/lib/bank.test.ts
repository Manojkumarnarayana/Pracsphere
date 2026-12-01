import { describe, expect, it } from "vitest";

import {
  allocationSummary, allocationsBody, bankFilter, bankOptions, bankShareText, bulkOk, changeCondition, countConditions, emiParts, isGroup, levelTone,
  matchBody, newCondition, oldestFirst, ruleBody, splitAmounts, splitLeft, treeComplete, whatsappUrl, type BankRuleT, type RuleTree,
  ACTION_META, cashBars, monthLabel, undoEffect,
} from "./bank";

const icici = {
  account_name: "FITVERA ACTIVEWEAR PRIVATE LIMITED", bank_name: "ICICI Bank", account_no: "000111222333", account_kind_label: "Current",
  ifsc: "ICIC0005695", branch: "Hyderabad-Kismatpur", micr: "500229221", swift: "", upi: "",
};

describe("bank details text", () => {
  it("lists the filled fields, one per line, ready for WhatsApp", () => {
    expect(bankShareText(icici)).toBe([
      "*Bank details*", "Account holder: FITVERA ACTIVEWEAR PRIVATE LIMITED", "Bank: ICICI Bank", "Account no: 000111222333",
      "Account type: Current", "IFSC: ICIC0005695", "Branch: Hyderabad-Kismatpur", "MICR: 500229221",
    ].join("\n"));
    expect(whatsappUrl("a b\nc")).toBe("https://wa.me/?text=a%20b%0Ac");
  });
});

describe("bank pickers", () => {
  const list = [
    { id: "1", name: "ICICI current", bank_key: "ICICI0023", is_active: true, archived: false },
    { id: "2", name: "Old SBI", bank_key: "SBI0001", is_active: false, archived: true },
    { id: "3", name: "HDFC", bank_key: "HDFC9", is_active: false, archived: false },
  ];
  it("offers active accounts as KEY · name, keeping the current choice", () => {
    expect(bankOptions(list).map((o) => o.label)).toEqual(["ICICI0023 · ICICI current"]);
    expect(bankOptions(list, "2").map((o) => o.label)).toEqual(["ICICI0023 · ICICI current", "SBI0001 · Old SBI (archived)"]);
  });
  it("finds an account by its key or name", () => {
    const [o] = bankOptions(list);
    expect(bankFilter("icici00", o)).toBe(true);
    expect(bankFilter("current", o)).toBe(true);
    expect(bankFilter("hdfc", o)).toBe(false);
  });
});

describe("match candidates", () => {
  const group = { links: [{ key: "payment:a", amount: "600.00" }, { key: "payment:b", amount: "400.00" }], fee: { amount: "23.60", tax_rate: "18" } };
  it("colours the levels, a tie always to check", () => {
    expect([1, 2, 3, 4].map((level) => levelTone({ level: level as 1, tie: false }))).toEqual(["green", "blue", "orange", "slate"]);
    expect(levelTone({ level: 4, tie: true })).toBe("orange");
  });
  it("sends the links, and the fee with GST for a settlement", () => {
    expect(matchBody({ links: [{ key: "expense:x", amount: "500.00" }], fee: null })).toEqual({ links: [{ key: "expense:x", amount: "500.00" }], remember: false });
    expect(matchBody(group, { gstin: "36AAACI1195H1ZX" }, true)).toEqual({
      links: group.links, remember: true, fee: { amount: "23.60", tax_rate: "18", gstin: "36AAACI1195H1ZX" } });
    expect(matchBody(group, { tax_rate: "0", account_id: "acc1" }).fee).toEqual({ amount: "23.60", tax_rate: "0", gstin: "", account_id: "acc1" });
  });
});

describe("review drawer helpers (BK2-04)", () => {
  const bills = [
    { id: "a", number: "INV-101", doc_date: "2026-11-01", grand_total: "15000.00", balance_due: "15000.00" },
    { id: "b", number: "INV-102", doc_date: "2026-11-02", grand_total: "10000.00", balance_due: "10000.00" },
  ];
  it("allocates oldest first only when asked, and balances to the paisa", () => {
    expect(oldestFirst(bills, 25000)).toEqual({ a: 15000, b: 10000 });
    expect(oldestFirst(bills, "18000.50")).toEqual({ a: 15000, b: 3000.5 });
    const s = allocationSummary(25000, { a: 15000, b: 10000 }, bills);
    expect(s).toMatchObject({ allocated: 25000, unallocated: 0, balanced: true, over: false });
    expect(allocationSummary(20000, { a: 15000 }, bills)).toMatchObject({ unallocated: 5000, balanced: false, over: false });
    expect(allocationSummary(25000, { a: 20000 }, bills)).toMatchObject({ over: true, overBill: "INV-101" });
    expect(allocationSummary(10000, { a: 15000 }, bills).over).toBe(true);
    expect(allocationsBody({ a: 15000, b: 0, c: null })).toEqual([{ document_id: "a", amount: "15000.00" }]);
  });
  it("counts what a split leaves of the line", () => {
    expect(splitLeft("-10000.00", [{ amount: 8500 }, { amount: 1450 }, { amount: 50 }])).toBe(0);
    expect(splitLeft("-10000.00", [{ amount: 8500 }, { amount: "1449.99" }, {}])).toBe(50.01);
    expect(splitLeft("100", [{ amount: 60 }, { amount: 50 }])).toBe(-10);
  });
  it("fills the Loan EMI parts from the chart by name", () => {
    const parts = emiParts([{ id: "1", name: "Term Loans", account_type: "non_current_liability" },
                            { id: "2", name: "Interest Expense", account_type: "expense" }, { id: "3", name: "Bank Fees and Charges", account_type: "expense" }]);
    expect(parts.map((p) => p.account_id)).toEqual(["1", "2", "3"]);
    expect(parts.every((p) => p.type === "other_withdrawal")).toBe(true);
  });
});

describe("bank rules (BK2-05)", () => {
  it("starts and changes conditions, keeping a value only when it still fits", () => {
    expect(newCondition()).toEqual({ field: "description", op: "contains", value: "" });
    expect(newCondition("amount")).toEqual({ field: "amount", op: "equals", value: "" });
    const c = { field: "description", op: "contains", value: "CashDepChgs" };
    expect(changeCondition(c, { op: "starts_with" }).value).toBe("CashDepChgs");
    expect(changeCondition(c, { op: "in" }).value).toEqual([]);
    expect(changeCondition(c, { field: "reference" })).toEqual({ field: "reference", op: "contains", value: "CashDepChgs" });
    expect(changeCondition(c, { field: "amount" })).toEqual({ field: "amount", op: "equals", value: "" });  // text test does not fit an amount
    expect(changeCondition({ field: "amount", op: "gt", value: "5" }, { op: "between" }).value).toEqual(["", ""]);
  });
  it("counts conditions and knows when a tree is filled in", () => {
    const t: RuleTree = { all: [{ field: "description", op: "contains", value: "rent" },
                                { any: [{ field: "amount", op: "between", value: ["100", "500"] }, { field: "vpa", op: "in", value: ["a@ybl"] }] }] };
    expect(countConditions(t)).toBe(3);
    expect(isGroup(t) && !isGroup({ field: "x", op: "equals", value: "" })).toBe(true);
    expect(treeComplete(t)).toBe(true);
    expect(treeComplete({ all: [{ field: "amount", op: "between", value: ["100", ""] }] })).toBe(false);
    expect(treeComplete({ any: [] })).toBe(false);
    expect(treeComplete({ all: [{ field: "vpa", op: "in", value: [] }] })).toBe(false);
  });
  it("splits a line by a template as the server does", () => {
    expect(splitAmounts([{ percent: "60" }, { amount: "1500" }, {}], 10000)).toEqual([6000, 1500, 2500]);
    expect(splitAmounts([{ percent: "33.33" }, {}], 100)).toEqual([33.33, 66.67]);
    expect(splitAmounts([{ amount: "100" }, {}], 100)).toBeNull();  // nothing left for the rest
    expect(splitAmounts([{ percent: "10" }, { percent: "20" }], 100)).toBeNull();  // no rest part
  });
  it("takes match suggestions in bulk only with one entry to link", () => {
    expect(bulkOk({ kind: "match", links: [{ key: "payment:1" }] })).toBe(true);
    expect(bulkOk({ kind: "match", links: [], confidence: "medium" })).toBe(false);
    expect(bulkOk({ type: "split" })).toBe(true);
    expect(bulkOk({ type: "expense", confidence: "medium" })).toBe(false);
    expect(bulkOk({ type: "expense", error: { code: "locked" } })).toBe(false);
  });
  it("builds the body to switch a rule off or move it", () => {
    const r = { id: "r1", name: "SMS", kind: "posting", bank_account_id: null, direction: "withdrawal", conditions: { all: [] }, action: { type: "expense" },
                mode: "ready", status: "active", version: 3, priority: 2, stop: true, sentence: "", problems: [] } as unknown as BankRuleT;
    expect(ruleBody(r, { status: "disabled" })).toEqual({ name: "SMS", kind: "posting", bank_account_id: null, direction: "withdrawal",
      conditions: { all: [] }, action: { type: "expense" }, mode: "ready", status: "disabled", priority: 2, stop: true });
  });
});

describe("banking overview", () => {
  it("gives every action a tag, a button and a design-system tone", () => {
    const keys = ["opening", "check", "exact", "ready", "exceptions", "review", "reconcile", "reconciled"] as const;
    for (const k of keys) {
      expect(ACTION_META[k].tag).toBeTruthy();
      expect(ACTION_META[k].button).toBeTruthy();
    }
    expect(ACTION_META.reconciled.tone).toBe("green");
    expect(ACTION_META.exceptions.tone).toBe("red");
    expect(ACTION_META.review.tone).toBe("orange");
  });
  it("labels months and scales the cash bars to the largest month", () => {
    expect(monthLabel("2026-10")).toBe("Oct 26");
    expect(monthLabel("2027-01")).toBe("Jan 27");
    expect(cashBars([{ month: "2026-10", deposits: "500.00", withdrawals: "1000.00" }, { month: "2026-11", deposits: "250", withdrawals: "0" }]))
      .toEqual([{ month: "2026-10", in: 50, out: 100 }, { month: "2026-11", in: 25, out: 0 }]);
    expect(cashBars([{ month: "2026-10", deposits: "0", withdrawals: "0" }])).toEqual([{ month: "2026-10", in: 0, out: 0 }]);
  });
});

describe("undo text", () => {
  it("says what happens to the records made or matched", () => {
    expect(undoEffect({ status: "categorized", links: [{ origin: "created" }] })).toMatch(/^The transaction made from this line is deleted/);
    expect(undoEffect({ status: "matched", links: [{ origin: "matched" }] })).toMatch(/^The matched transaction stays in the books/);
    expect(undoEffect({ status: "matched", links: [{ origin: "matched" }, { origin: "created" }] })).toContain("the fee recorded with the match is deleted");
  });
});
