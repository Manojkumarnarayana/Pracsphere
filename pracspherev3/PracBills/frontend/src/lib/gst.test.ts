import { describe, expect, it } from "vitest";
import { dmy, fyList, fyOf, fyRange, money, monthRange } from "./format";
import { code128B } from "./code128";
import { docTotals, exclusive, isIntra, lineTax, validGstin } from "./gst";

describe("gst preview", () => {
  it("splits CGST/SGST within the state and IGST across states", () => {
    expect(lineTax({ qty: 2, rate: 500, tax_rate: 5 }, true, true)).toMatchObject({ taxable: 1000, cgst: 25, sgst: 25, igst: 0, total: 1050 });
    expect(lineTax({ qty: 3, rate: 333.33, tax_rate: 5 }, false, true)).toMatchObject({ taxable: 999.99, igst: 50 });
    expect(lineTax({ qty: 1, rate: 100, discount: 10, tax_rate: 18 }, true, true).taxable).toBe(90);
    expect(lineTax({ qty: 1, rate: 100, discount: 15, discount_type: "amt", tax_rate: 18 }, true, true).taxable).toBe(85);
    expect(lineTax({ qty: 1, rate: 100, tax_rate: 18, tax_category: "exempt" }, true, true).total).toBe(100);
  });
  it("rounds the grand total to the rupee", () => {
    const t = docTotals([{ qty: 3, rate: 333.33, tax_rate: 5 }], false, true, true);
    expect(t.grand_total).toBe(1050);
    expect(t.round_off).toBe(0.01);
  });
  it("treats exports and SEZ as inter-state", () => {
    expect(isIntra("36", "36", "regular")).toBe(true);
    expect(isIntra("36", "36", "sez_with_payment")).toBe(false);
    expect(exclusive(118, 18)).toBe(100);
  });
  it("checks the GSTIN check digit", () => {
    expect(validGstin("27AAPFU0939F1ZV")).toBe(true);
    expect(validGstin("27AAPFU0939F1ZX")).toBe(false);
  });
});

describe("format", () => {
  it("formats Indian money and dates", () => {
    expect(money("123456.5")).toBe("1,23,456.50");
    expect(dmy("2026-11-05")).toBe("05-11-2026");
  });
  it("works out financial years", () => {
    expect(fyOf("2026-03-31")).toBe("2025-26");
    expect(fyOf("2026-04-01")).toBe("2026-27");
    expect(fyRange("2026-27")).toEqual({ from: "2026-04-01", to: "2027-03-31" });
    expect(fyList("2026-27", 3)).toEqual(["2026-27", "2025-26", "2024-25"]);
    expect(monthRange("2028-02-10")).toEqual({ from: "2028-02-01", to: "2028-02-29" });
  });
});

describe("code128", () => {
  it("encodes start, data, checksum and stop with 11 modules per symbol (13 for stop)", () => {
    const w = code128B("10000001");
    expect(w.length).toBe(6 * (1 + 8 + 1) + 7);
    expect(w.slice(0, 6).reduce((a, b) => a + b, 0)).toBe(11);
    expect(w.slice(-7).reduce((a, b) => a + b, 0)).toBe(13);
  });
});
