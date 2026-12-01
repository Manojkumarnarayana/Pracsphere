Build a "Profitability" view (lot-wise margin analysis) for PracFinance — visual, not data-entry. Do not remove existing features. Read PracInventory, PracPayables (bills), PracBilling (invoices), PracLedger and the shared shell/period picker first.

1. Lots (PracInventory)
- Each inventory purchase line on an approved supplier bill creates a lot: lot no, item, supplier, source/location, purchase date, qty (kg, also bags with kg-per-bag conversion), rate.
- Landed cost per lot = purchase value + allocated direct costs. Direct costs come from bill lines / expenses tagged to the lot (freight inward, carriage inward, labour/hamali, commission, transport, packaging, storage). Allow allocating one expense across several lots by kg or value. Unallocated direct costs show as a warning, never silently dropped.
- Shrinkage/weight loss per lot (kg) recorded via stock count or a quick "record loss" action; landed cost per kg is recalculated on kg actually available.

2. Sales → lot matching
- Each sales invoice line (item, kg, rate) is matched to lots automatically by FIFO (option: specific lot chosen on the invoice).
- Matching view: drag a sale chip onto another lot to re-match; partial matches split automatically. Every re-match is audit-logged.
- Per match: kg, sale value, landed cost, gross margin, margin per kg.

3. Visual dashboard (main screen, uses the shared period/range picker)
- KPI strip: kg bought, kg sold, kg in stock, avg landed cost/kg, avg sale price/kg, net margin/kg, total lot margin.
- Sankey: lots (left) → customers/invoices (right), width toggle kg/₹, colour by margin per kg.
- Lot cards grid: lot, supplier, days held, sold vs remaining bar, landed cost/kg, avg sale/kg, margin/kg with green/amber/red, click → lot detail.
- Lot detail: per-kg waterfall (purchase rate → + each direct cost → + shrinkage → landed cost → sale price → net margin/kg), list of sales matched, timeline of purchase/sales/losses.
- Rankings: margin/kg and total margin by customer, supplier/source, week/month (bar charts), and scatter of days-held vs margin/kg.
- P&L bridge (waterfall): total lot margin → minus overheads by expense group (rent, salaries, power, etc.) → net profit; must tie to PracLedger P&L for the same range and show any difference.

4. Rules
- Read-only analysis: never post journals; source documents remain the truth.
- Respect entity, period close and permissions.
- Indian number format; amounts per kg with 2 decimals.
- Empty states that explain what's missing (e.g. "Create items and post purchase bills to see lots").

5. Tests & delivery
- Tests: landed cost allocation, FIFO matching incl. partial lots, re-match, shrinkage effect on cost/kg, P&L bridge ties to ledger.
- Lint, type-check, tests. Report files changed and screenshots of dashboard, Sankey, lot detail waterfall and P&L bridge.
