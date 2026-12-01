import { describe, expect, it } from "vitest";

import { parseDate } from "../expenses/sheetCore";
import { evalAmount, headMappingIssue, isExpression, parseDirection, parseMode, projectRecorded, readBulk, similarParties } from "./core";

describe("evalAmount", () => {
  it("works out sums the way one-cashbook does", () => {
    expect(evalAmount("5000+2000*2")).toBe(9000);
    expect(evalAmount("100 + 200*3")).toBe(700);
    expect(evalAmount("120+80")).toBe(200);
    expect(evalAmount("(250+50)/4")).toBe(75);
    expect(evalAmount("₹1,23,456.50")).toBe(123456.5);
    expect(evalAmount("10/3")).toBe(3.33);
    expect(evalAmount(".5+.5")).toBe(1);
  });
  it("refuses anything that is not a positive amount", () => {
    for (const bad of ["", "abc", "alert(1)", "5/0", "100-200", "0", "(1+2", "1+", "2**3", "1e3", "1..2"]) expect(evalAmount(bad)).toBeNull();
  });
  it("tells a sum from a plain number", () => {
    expect(isExpression("450")).toBe(false);
    expect(isExpression("₹1,200.50")).toBe(false);
    expect(isExpression("120+80")).toBe(true);
    expect(isExpression("(5)")).toBe(true);
  });
});

describe("sheet words", () => {
  it("reads in and out", () => {
    expect(parseDirection("Cash In")).toBe("in");
    expect(parseDirection(" OUT ")).toBe("out");
    expect(parseDirection("-")).toBe("out");
    expect(parseDirection("maybe")).toBeNull();
  });
  it("reads modes", () => {
    expect(parseMode("")).toBe("cash");
    expect(parseMode("GPay")).toBe("upi");
    expect(parseMode("Credit/Debit Card")).toBe("card");
    expect(parseMode("NEFT")).toBe("net_banking");
    expect(parseMode("Chq")).toBe("cheque");
    expect(parseMode("barter")).toBeNull();
  });
});

describe("readBulk", () => {
  const iso = (t: string) => parseDate(t);
  it("reads pasted rows, skips the header and signs", () => {
    const { rows, problems } = readBulk([
      ["Date", "In/Out", "Amount", "Party", "Head", "Mode", "Remarks", "Bill no."],
      ["16-11-2026", "In", "5000+2000*2", "Sai Kumar (Owner)", "Imprest top-up", "", "Opening imprest", ""],
      ["16-11-2026", "", "-450", "Sri Lakshmi Stationers", "Printing & Stationery", "Cash", "A4 paper", "1182"],
      ["", "", "", "", "", "", "", ""],
    ], iso);
    expect(problems).toEqual([]);
    expect(rows.map((r) => [r.direction, r.amount, r.entry_date, r.mode])).toEqual([["in", "9000.00", "2026-11-16", "cash"], ["out", "450.00", "2026-11-16", "cash"]]);
    expect(rows[1].bill_reference).toBe("1182");
  });
  it("names what is wrong in each row", () => {
    const { problems } = readBulk([["32-11-2026", "Maybe", "abc", "", "", "Barter"]], iso);
    expect(problems).toHaveLength(1);
    expect(problems[0].row).toBe(1);
    expect(problems[0].message).toContain("date");
    expect(problems[0].message).toContain("not In or Out");
    expect(problems[0].message).toContain("party missing");
  });
});

describe("Cash Sheet projection (recorded balance after saving)", () => {
  it("adds new rows, the change on edited saved rows, and marks the rows it used", () => {
    const p = projectRecorded(577, [
      { key: "a", id: null, direction: "in", amount: 1000, dirty: true },
      { key: "b", id: null, direction: "out", amount: 200, dirty: true },
      { key: "c", id: "x", direction: "out", amount: 150, dirty: true, saved: { direction: "out", amount: 100 } }, // 50 more out
      { key: "d", id: "y", direction: "out", amount: 80, dirty: false, saved: { direction: "out", amount: 80 } }, // unchanged
      { key: "e", id: null, direction: "out", amount: 0, dirty: true }, // no amount yet
    ]);
    expect(p.balance).toBe(577 + 1000 - 200 - 50);
    expect(p.used).toEqual(["a", "b", "c"]);
  });
  it("counts a saved row flipped from cash out to cash in twice", () => {
    expect(projectRecorded(0, [{ key: "a", id: "x", direction: "in", amount: 100, dirty: true, saved: { direction: "out", amount: 100 } }]).balance).toBe(200);
  });
});

describe("configuration checks", () => {
  const party = (id: string, name: string, phone = "", email = "") => ({ id, name, kind: "supplier" as const, phone, email, employee_id: null, hub_party_id: "", active: true });
  it("finds possible duplicate parties before saving", () => {
    const ps = [party("1", "Sharma & Sons Pvt Ltd", "+91 98765 43210"), party("2", "Mr. Ramesh Kumar"), party("3", "Airtel", "", "bills@airtel.in")];
    expect(similarParties({ name: "sharma and sons" }, ps).map((x) => x.party.id)).toEqual(["1"]);
    expect(similarParties({ name: "Ramesh Kumar" }, ps)[0].why).toBe("same name");
    expect(similarParties({ name: "New", phone: "9876543210" }, ps)[0].why).toBe("same phone");
    expect(similarParties({ name: "X", email: "BILLS@airtel.in" }, ps)[0].party.id).toBe("3");
    expect(similarParties({ name: "Ramesh Kumar" }, ps, "2")).toEqual([]); // itself
  });
  it("flags a head booked to another category's ledger (the live Travel & Accommodation -> Meals case)", () => {
    const cats = [{ id: "t", name: "Travel & Accommodation", path: "Travel & Accommodation", ledger_effective: "", usable: true },
      { id: "m", name: "Meals", path: "Meals", ledger_effective: "Staff Welfare", usable: true }];
    const head = { id: "h", name: "Travel & Accommodation", kind: "expense" as const, ledger: "Meals", expense_category_id: "t", active: true };
    expect(headMappingIssue(head, cats)).toMatch(/belongs to another category \(Meals\)/);
    expect(headMappingIssue({ ...head, ledger: "" }, cats)).toBe("");
    expect(headMappingIssue({ ...head, expense_category_id: null }, cats)).toMatch(/Not linked/);
    expect(headMappingIssue({ ...head, kind: "receipt" }, cats)).toBe("");
  });
});
