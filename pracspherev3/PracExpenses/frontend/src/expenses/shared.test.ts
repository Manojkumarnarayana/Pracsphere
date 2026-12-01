import { describe, expect, it } from "vitest";

import { ddmmyyyy, includedTax, money } from "./shared";

describe("expense money helpers", () => {
  it("works out the GST inside a tax-inclusive total, as the server does", () => {
    expect(includedTax(2360, 18)).toBe(360);
    expect(includedTax(2000, 5)).toBe(95.24);
    expect(includedTax(850, 0)).toBe(0);
  });
  it("shows rupees in Indian grouping and dates as DD-MM-YYYY", () => {
    expect(money("123456.5")).toBe("₹1,23,456.50");
    expect(ddmmyyyy("2026-11-16")).toBe("16-11-2026");
  });
});
