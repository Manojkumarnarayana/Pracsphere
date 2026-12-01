import { describe, expect, it } from "vitest";
import { renderToString } from "react-dom/server";

import { buildXlsx, compareCells, DataTable, matchCell } from "./ui";

describe("compareCells", () => {
  it("compares numbers, money text, dates and natural text", () => {
    expect(compareCells("1,234.00", "999.00")).toBeGreaterThan(0);  // money with grouping is a number
    expect(compareCells("₹ 10", 9)).toBeGreaterThan(0);
    expect(compareCells("2026-11-02", "2026-02-11")).toBeGreaterThan(0);  // ISO dates as text
    expect(compareCells("INV-2", "INV-10")).toBeLessThan(0);  // natural order
    expect(compareCells("apple", "Banana")).toBeLessThan(0);  // case does not matter
  });
});

describe("DataTable", () => {
  const rows = [{ id: "a", name: "Ravi", status: "paid", total: "200.00" }, { id: "b", name: "Asha", status: "due", total: "50.00" },
                { id: "c", name: "Kiran", status: "paid", total: "10.00" }];
  const columns = [{ title: "Name", dataIndex: "name" }, { title: "Status", dataIndex: "status" },
                   { title: "Total", dataIndex: "total", align: "right" as const }, { title: "", key: "x", render: () => "edit" }];

  it("makes each column title the filter (no filter icon) and offers the Excel download", () => {
    const html = renderToString(<DataTable rowKey="id" dataSource={rows} columns={columns} pagination={false} />);
    expect((html.match(/class="pr-th-filter"/g) ?? []).length).toBe(3);
    expect(html).not.toContain("ant-table-filter-trigger");
    expect(html).toContain(">Excel<");
    expect(renderToString(<DataTable rowKey="id" dataSource={rows} columns={columns} pagination={false} exportable={false} />)).not.toContain(">Excel<");
  });

  it("adds S.No, sort and a filter on every data column, none on the actions column", () => {
    const html = renderToString(<DataTable rowKey="id" dataSource={rows} columns={columns} pagination={false} />);
    expect(html).toContain(">S.No<");
    expect(html).toMatch(/>1<\/td>[\s\S]*>2<\/td>[\s\S]*>3<\/td>/);
    for (const name of ["name", "status", "total"]) expect(html).toContain(`Filter by ${name}`);
    expect((html.match(/ant-table-column-sorters/g) ?? []).length).toBe(3);
  });

  it("leaves out what a fixed form asks it to", () => {
    const html = renderToString(<DataTable rowKey="id" dataSource={rows} columns={columns} pagination={false}
                                           serial={false} sortable={false} filterable={false} />);
    expect(html).not.toContain(">S.No<");
    expect(html).not.toContain("Filter by");
    expect(html).not.toContain("ant-table-column-sorters");
  });
});

describe("matchCell (what is typed in a header box)", () => {
  it("finds text anywhere, whatever the case", () => {
    expect(matchCell("card", "EZY/ICICIPOS Card settlement")).toBe(true);
    expect(matchCell("  UPI ", "EZY/ICICIPOS Card settlement")).toBe(false);
    expect(matchCell("", "anything")).toBe(true);
  });
  it("compares amounts with > < >= <= = and finds them with or without commas", () => {
    expect(matchCell(">5000", "8,380.42", "8380.42")).toBe(true);
    expect(matchCell("<=5000", "8,380.42", "8380.42")).toBe(false);
    expect(matchCell("=30000", "30,000.00", "30000.00")).toBe(true);
    expect(matchCell(">5000", "", null)).toBe(false);          // an empty amount never passes a comparison
    expect(matchCell("30000", "30,000.00", "30000.00")).toBe(true);
    expect(matchCell("8,380", "8380.42", "8380.42")).toBe(true);
  });
  it("finds a date as shown or as stored", () => {
    expect(matchCell("01-11-2026", "2026-11-01", "2026-11-01")).toBe(true);
    expect(matchCell("11-2026", "2026-11-01", "2026-11-01")).toBe(true);
    expect(matchCell("2026-11", "2026-11-01", "2026-11-01")).toBe(true);
    expect(matchCell("10-2026", "2026-11-01", "2026-11-01")).toBe(false);
  });
});

describe("buildXlsx", () => {
  it("writes a zip with the sheet, numbers as numbers and dates as dates", () => {
    const bytes = buildXlsx(["Date", "Details", "Deposits"], [["2026-11-01", "Card <settlement> & co", 8380.42], ["2026-10-31", "", null]]);
    const text = new TextDecoder().decode(bytes);
    expect(text.startsWith("PK")).toBe(true);
    expect(text).toContain("xl/worksheets/sheet1.xml");
    expect(text).toContain('<c r="C2" s="3"><v>8380.42</v></c>');
    expect(text).toContain('<c r="A2" s="2"><v>46327</v></c>');     // 01-11-2026 as an Excel date
    expect(text).toContain("Card &lt;settlement&gt; &amp; co");
    expect(text).toContain('<autoFilter ref="A1:C3"/>');
  });
});
