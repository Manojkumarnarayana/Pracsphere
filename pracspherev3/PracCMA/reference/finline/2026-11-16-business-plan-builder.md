# Finline Business Plan Builder: study (16-11-2026)

Source: `app.finline.in/business-plan/start` (Sai's account), walked through in his Chrome with dummy data
("Test Agro Foods", Pvt Ltd, millet snacks, Rs. 8 lakh revenue and Rs. 6.5 lakh expenses a month, Rs. 25 lakh debt for a bank loan).
Sai asked for it to be integrated into PracCMA. The dummy plan is still in his Finline account.

## Wizard (30 steps, one question per screen, "Takes about 8 minutes")
1 business name · 2 one-sentence description (140 chars) · 3 country · 4 legal structure (sole proprietor, partnership, LLP,
private limited, public limited, NGO / trust, cooperative, other) · 5 year founded (skippable) · 6 industry (search) ·
7 business model (B2B, B2C, B2B2C, marketplace, SaaS, other) · 8 stage (idea, MVP, early traction, steady, scaling,
established) · 9 purpose (investor funding, bank / loan, internal roadmap, government grant, business visa, franchise,
accelerator, strategic partnership, M&A, land / government, pre-IPO, board reporting) · 10 tone (professional, friendly,
formal) · 11 main product · 12 what it does and who it is for · 13 price · 14 differentiator (skippable) · 15 ideal customer ·
16 geography (skippable) · 17 market size (skippable) · 18 top 3 competitors · 19 primary founder (name, role) ·
20 founder background (skippable) · 21 team size · (22 skipped by the counter) · 23 monthly revenue (or pre-revenue) ·
24 monthly expenses · 25 seeking funding (yes, no, exploring) · 26 amount · 27 type (equity, debt / loan, convertible note,
grant, mixed, other) · 28 projection years (3, 5, 7, 10) · 29 mission · 30 vision, then 12-month goal and key risks
(the counter stays at "30 / 30").

## Editor
14 sections with "Mark reviewed" and "n of 14 sections reviewed": Cover page, Executive summary, Company description,
Market analysis, Business model, Organisation & management, Products & services, Marketing & sales, Operations plan,
Human resource plan, Financial plan, Funding request, Risk assessment, Appendices. "Generate draft" writes the 13 text
sections one at a time (about 20 seconds each). Rich-text editor per section. Export: PDF, Word (.docx), Excel (.xlsx).

Financial plan is a calculator, not AI text: Assumptions (year-1 revenue, growth, COGS %, salaries, rent, marketing,
utilities, other opex, opex growth, capex, depreciation life, receivable / payable / inventory days, equity, loan amount,
rate, tenure, tax rate, projection years) then P&L, Cash flow, Balance sheet, Ratios, Break-even, Scenarios (70 / 100 / 130 %).

## Defects found (what PracCMA must not repeat)
1. COGS 40 % charged on top of the full monthly expenses: Year 1 shows a Rs. 21.4 lakh loss for a business earning
   about Rs. 18 lakh a year.
2. The Rs. 25 lakh debt asked for is put in as equity: loan 0, interest 0, DSCR and debt / equity 0.00.
3. The AI text contradicts the model (text: DSCR 5.3x and Rs. 18 lakh profit; model: DSCR 0 and a loss).
4. The AI invents facts never entered: founder capital Rs. 5 lakh, family loans Rs. 2 lakh, property worth Rs. 45 lakh,
   capacity of 15,000 units a month.
5. Balance sheet with negative cash (down to -Rs. 28 lakh) and negative total assets, no funding line; ROE from -594 % to
   +231 %; asset turnover 0.00 in years 2-4.
6. Tax charged in year 4 without setting off the earlier losses.
7. Cover dated "January 2025"; step counter jumps 21 to 23 and stays at 30 / 30 for three screens; Financial plan stays
   "Not started".

## How PracCMA takes it (Project report, 16-11-2026)
- Same 14 sections, as a checklist in any order (root Hard Rule 3), reviewed ones green; Word and PDF downloads.
- The questionnaire keeps Finline's questions except those the CMA report already answers (name, constitution,
  address, activity, years, loan amounts, every figure) and adds what a bank asks: several promoters with background,
  capacity, premises, process, suppliers, licences, use of funds, promoters' contribution, security, existing banker.
- The Financial plan is the CMA engine's own result (no second model: defects 1, 2, 5, 6 cannot happen), and the AI is
  given only those figures and the answers (defects 3, 4): it must write "[to be provided: ...]" for anything missing,
  and any number in its draft that is not in the facts is listed as a figure to check.
- Not taken: Excel export of the plan (the CMA Excel already carries the figures), break-even and 70 / 130 % scenarios
  (spec/09 Q19).
