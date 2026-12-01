"""Functional track, Loans: MSME bank finance, CMA data and project reports, credit appraisal, retail loans."""

COURSES = [
    {
        "key": "loans-msme-bank-finance",
        "track": "functional", "category": "loans",
        "title": "Bank finance for MSMEs",
        "summary": "Term loans and working capital, MSME classification, Udyam, CGTMSE and Mudra.",
        "level": "beginner", "cover": "forest", "tags": ["Loans", "MSME", "CGTMSE", "Mudra"], "certificate": True,
        "description": """
The starting point for loan-syndication work: what kind of loan a client needs, which schemes help, and what the bank
will ask for. Figures checked on 20-11-2026.
""",
        "sections": [
            {"title": "Kinds of finance", "lessons": [
                {"title": "Term loans and working capital", "minutes": 7, "body": """
## Term loan
For buying fixed assets: machinery, a building, vehicles, or a new project. Repaid in instalments over 3 to 10 years,
usually after a moratorium. Sized on the project cost less the promoter's margin (often 20–25%).

## Working capital
For running the business: stock, debtors and day-to-day expenses.
- **Cash credit (CC)**: drawn against stock and debtors (hypothecation); the drawing power is worked out each month from
  the stock statement, after the bank's margin.
- **Overdraft (OD)**: often against property or fixed deposits.
- **Bill discounting** and **letters of credit / bank guarantees** (non-fund based).

Interest on CC and OD is charged on the amount actually used, not the limit.

## Matching the need to the product
Never fund fixed assets out of working capital: it starves the business of cash. Long-term needs go to term loans.
"""},
                {"title": "MSME classification and Udyam", "minutes": 6, "body": """
From 1 April 2025 an enterprise is classified on both investment in plant, machinery or equipment and turnover:

| Category | Investment up to | Turnover up to |
| Micro | ₹2.5 crore | ₹10 crore |
| Small | ₹25 crore | ₹100 crore |
| Medium | ₹125 crore | ₹500 crore |

**Udyam registration** is free and online on the Udyam portal, with Aadhaar of the proprietor, partner or director, and
the PAN and GSTIN of the enterprise. The certificate is the gateway to priority-sector lending, collateral-free loans,
and protection against delayed payments.
"""},
            ]},
            {"title": "Government-backed schemes", "lessons": [
                {"title": "CGTMSE and Mudra", "minutes": 7, "body": """
## CGTMSE
The Credit Guarantee Fund Trust for Micro and Small Enterprises guarantees loans that banks and NBFCs give **without
collateral or third-party guarantee** to micro and small enterprises.
- Ceiling raised to **₹10 crore** per borrower from 1 April 2025 (earlier ₹5 crore).
- Cover is generally 75% to 85% of the amount in default, higher for micro loans, women entrepreneurs and some regions.
- The borrower pays an annual guarantee fee, usually passed on by the bank.

## Mudra (PMMY)
Loans for non-farm income-generating micro enterprises through banks, NBFCs and MFIs:
| Category | Loan up to |
| Shishu | ₹50,000 |
| Kishore | ₹5 lakh |
| Tarun | ₹10 lakh |
| Tarun Plus (for those who repaid a Tarun loan) | ₹20 lakh |
"""},
                {"title": "What the bank will ask for", "minutes": 6, "body": """
- KYC of the firm and every promoter and guarantor; Udyam certificate; GST registration.
- Financial statements and income-tax returns for the last 2–3 years, with the audit report where applicable.
- Provisional figures for the current year and projections for the loan period (CMA data).
- Bank statements of all accounts for 12 months.
- GST returns for 12 months, to match turnover.
- Quotations for the assets to be bought; project report for a new project.
- Details of existing loans with sanction letters and repayment track.
- Property documents for any collateral.

A complete, consistent file is the biggest single factor in how fast a loan is sanctioned.
"""},
            ]},
        ],
        "quiz": [
            ("A client needs funds to hold more stock for the festive season. The right product is…",
             "Cash credit (working capital)", ["A 7-year term loan", "A home loan", "A bank guarantee"],
             "Stock and debtors are funded by working capital such as cash credit."),
            ("What is the investment limit for a micro enterprise from April 2025?", "₹2.5 crore",
             ["₹1 crore", "₹10 crore", "₹25 crore"], "Micro: investment up to ₹2.5 crore and turnover up to ₹10 crore."),
            ("What is the CGTMSE guarantee ceiling per borrower from April 2025?", "₹10 crore",
             ["₹2 crore", "₹5 crore", "₹50 lakh"], "The ceiling was raised from ₹5 crore to ₹10 crore."),
            ("Up to what amount can a Tarun Plus Mudra loan be given?", "₹20 lakh",
             ["₹10 lakh", "₹5 lakh", "₹50 lakh"], "Tarun Plus goes up to ₹20 lakh for borrowers who repaid a Tarun loan."),
            ("On a cash credit account, interest is charged on…", "The amount actually drawn",
             ["The full sanctioned limit", "The drawing power", "The stock value"],
             "CC and OD interest runs on the outstanding balance used."),
        ],
    },
    {
        "key": "loans-cma-project-report",
        "track": "functional", "category": "loans",
        "title": "CMA data and project reports",
        "summary": "The CMA forms, assessing working capital (turnover and MPBF methods), key ratios, and projections.",
        "level": "advanced", "cover": "slate", "tags": ["CMA", "Project report", "Working capital", "Ratios"],
        "certificate": True,
        "description": """
How we prepare CMA data and project reports for bank loan proposals. PracCMA produces the forms; this course explains
what goes into them and how a banker reads them.
""",
        "sections": [
            {"title": "The CMA format", "lessons": [
                {"title": "What CMA data contains", "minutes": 8, "body": """
CMA (Credit Monitoring Arrangement) data presents past, current and projected figures in the format banks use:

1. **Particulars of existing and proposed limits** with all banks.
2. **Operating statement**: sales, cost of sales, profit, for 2–3 audited years, the current year estimate and the
   projected years.
3. **Analysis of the balance sheet**: current and term liabilities, net worth, current and fixed assets.
4. **Comparative statement of current assets and current liabilities**, with holding periods (stock in days, debtors in
   days).
5. **Computation of maximum permissible bank finance (MPBF)**.
6. **Fund flow statement**.

Ratios and assumptions sheets go with it. Projections must agree with the client's past trend, GST returns and the
market; a banker distrusts a sudden jump with no reason.
"""},
                {"title": "Assessing working capital", "minutes": 9, "body": """
## Turnover method (Nayak Committee)
For smaller limits (commonly up to ₹5 crore for MSMEs):
- Working capital requirement = **25%** of projected annual turnover.
- Promoter's margin = **5%** of turnover (one-fifth of the requirement).
- Bank finance = **20%** of turnover.

## MPBF (Tandon Committee), second method
For larger limits:
- Working capital gap = total current assets – current liabilities other than bank borrowings.
- MPBF = 75% of current assets – current liabilities other than bank borrowings.
- So the borrower funds at least **25% of current assets** from long-term sources, and the current ratio comes to at
  least **1.33**.

## Cash budget method
Used for seasonal or project-type businesses where flows are lumpy.
"""},
            ]},
            {"title": "Reading the numbers", "lessons": [
                {"title": "Ratios bankers look at", "minutes": 8, "body": """
| Ratio | How it is worked out | Comfortable level (typical) |
| Current ratio | Current assets ÷ current liabilities | 1.33 or more |
| DSCR | (Profit after tax + depreciation + interest on term loans) ÷ (instalments + interest on term loans) | Average 1.5 or more; never below 1.2 |
| TOL / TNW | Total outside liabilities ÷ tangible net worth | 3 or less |
| Debt–equity | Long-term debt ÷ net worth | 2 or less |
| Interest coverage | EBITDA ÷ interest | 2 or more |
| Stock and debtor days | Holding period in days | In line with the industry and past years |

Bank policies differ; these are working benchmarks, not rules. Explain any ratio outside the range in the report.
"""},
                {"title": "Writing a project report", "minutes": 7, "body": """
A project report tells the bank why the project will pay back the loan. Sections:
1. The promoters: background, experience, net worth.
2. The project: product or service, location, capacity, technology, approvals.
3. Market: demand, competition, pricing, tie-ups.
4. Cost of project and means of finance (promoter margin, term loan, subsidy).
5. Assumptions: capacity use by year, prices, raw material, wages, power, credit periods.
6. Projected profitability, balance sheets and cash flows for the loan period.
7. Ratios (DSCR, break-even, payback, IRR) and repayment schedule.
8. Risks and how they are handled.

Use the client's real quotations and costs; never fill gaps with round numbers.
"""},
            ]},
        ],
        "quiz": [
            ("Under the turnover method, bank finance is normally…", "20% of projected turnover",
             ["25% of projected turnover", "75% of current assets", "5% of turnover"],
             "Requirement 25%, margin 5%, bank finance 20% of turnover."),
            ("Under Tandon's second method, the minimum current ratio works out to about…", "1.33",
             ["1.00", "2.00", "1.17"], "Funding 25% of current assets from long-term sources gives a current ratio of about 1.33."),
            ("Which ratio shows whether cash earnings can meet loan instalments?", "DSCR",
             ["Current ratio", "TOL/TNW", "Stock holding days"], "The debt service coverage ratio compares cash accruals to debt service."),
            ("Which CMA form carries sales, cost of sales and profit for past and projected years?", "Operating statement",
             ["Fund flow statement", "Particulars of existing limits", "Computation of MPBF"],
             "The operating statement holds the profit and loss figures."),
        ],
    },
    {
        "key": "loans-credit-appraisal",
        "track": "functional", "category": "loans",
        "title": "Credit appraisal, sanction and after",
        "summary": "Credit score, bank statement analysis, security, the sanction letter, monitoring and SMA/NPA.",
        "level": "intermediate", "cover": "dawn", "tags": ["Loans", "Credit appraisal", "NPA"], "certificate": False,
        "description": """
Looking at a proposal the way the bank's credit officer will, so that we spot problems before the bank does, and keep
the account healthy after sanction.
""",
        "sections": [
            {"title": "Before applying", "lessons": [
                {"title": "Credit bureau report and banking conduct", "minutes": 7, "body": """
## Credit report
Pull the credit report (CIBIL, Experian, Equifax or CRIF) of the business and every promoter. Look for:
- Score (individuals: 750+ is comfortable).
- Overdue amounts, settled or written-off accounts.
- Too many recent enquiries.
- Guarantees given for others.

## Bank statements (12 months)
- Credits that match sales in GST returns.
- Cheque and NACH bounces, especially for loan EMIs.
- Cash withdrawals and deposits that do not fit the business.
- Average balance, and for a CC account, how close it runs to the limit.

Fix what can be fixed (clear small overdues, correct wrong entries with the bureau) before the application goes in.
"""},
                {"title": "Security and margin", "minutes": 6, "body": """
- **Primary security**: the asset financed (hypothecation of stock, debtors, machinery; mortgage of the building).
- **Collateral security**: extra security such as property or deposits, not needed for loans covered by CGTMSE.
- **Personal guarantees** of promoters are common.

The bank keeps a **margin**: it lends only part of the value (for example 75% of stock, 60% of debtors up to 90 days).
Property is valued by the bank's valuer and its title checked by the bank's advocate; get the title documents in order
early.
"""},
            ]},
            {"title": "After sanction", "lessons": [
                {"title": "Reading the sanction letter", "minutes": 6, "body": """
Check every term with the client before acceptance:
- Limits, rate of interest (and the benchmark it is linked to), processing and other charges.
- Tenor, moratorium and repayment schedule.
- Security and guarantees.
- Pre-disbursement conditions: margin brought in, insurance, registered mortgage, documents.
- Covenants: stock statements by a date each month, audited accounts within a period, restrictions on dividends or
  further borrowing, and penalties for breach.
"""},
                {"title": "Monitoring, SMA and NPA", "minutes": 6, "body": """
Banks classify overdue accounts early:

| Status | Principal or interest overdue for |
| SMA-0 | 1–30 days |
| SMA-1 | 31–60 days |
| SMA-2 | 61–90 days |
| NPA | More than 90 days |

For a CC/OD account, staying above the drawing power or limit continuously for 90 days also makes it an NPA.

## Helping clients stay regular
- Diarise EMI and interest dates; keep funds a day earlier.
- Submit stock statements and renewal data on time; a late renewal can itself cause irregularity.
- Raise problems with the bank early: restructuring is possible before an account slips, much harder after.
"""},
            ]},
        ],
        "quiz": [
            ("An EMI is 45 days overdue. The account is classified as…", "SMA-1",
             ["SMA-0", "SMA-2", "NPA"], "31–60 days overdue is SMA-1."),
            ("When does a loan account become an NPA?", "When dues are overdue for more than 90 days",
             ["After 30 days overdue", "After any single bounce", "Only after legal notice"],
             "More than 90 days overdue makes it non-performing."),
            ("What is the primary security for a cash credit limit?", "Hypothecation of stock and debtors",
             ["A mortgage of the promoter's house", "A personal guarantee", "A fixed deposit of a relative"],
             "The asset financed (current assets) is the primary security."),
            ("Why match bank credits with GST returns before applying?",
             "The bank will check that banking turnover supports the declared sales",
             ["GST law requires it", "To compute TDS", "It is needed only for home loans"],
             "Turnover in returns and in the bank must tell the same story."),
        ],
    },
    {
        "key": "loans-retail",
        "track": "functional", "category": "loans",
        "title": "Home, property and personal loans",
        "summary": "Eligibility (FOIR), loan-to-value limits, documents, balance transfer and the tax angle.",
        "level": "beginner", "cover": "sand", "tags": ["Loans", "Home loan", "Retail"], "certificate": False,
        "description": """
Many clients ask us about home loans, loans against property and personal loans. This course covers what decides
eligibility and how to prepare the file.
""",
        "sections": [
            {"title": "Eligibility", "lessons": [
                {"title": "Income, FOIR and loan-to-value", "minutes": 7, "body": """
## FOIR
Lenders cap the share of monthly income that can go to all EMIs, the **fixed obligation to income ratio**, typically
40–60% depending on income level. Existing EMIs reduce the new loan you can get.

## Loan-to-value (housing loans, RBI limits)
| Loan amount | Maximum LTV |
| Up to ₹30 lakh | 90% |
| ₹30–75 lakh | 80% |
| Above ₹75 lakh | 75% |

Stamp duty and registration are generally outside the property value for LTV.

## Who is assessed
Salaried: net salary from payslips and Form 16 / 130. Self-employed: income from returns (usually two to three years),
with the bank adding back depreciation and some non-cash items.
"""},
            ]},
            {"title": "The file", "lessons": [
                {"title": "Documents and process", "minutes": 6, "body": """
1. KYC, income proofs (payslips, returns with computation, bank statements).
2. Property papers: sale agreement, title deeds chain, encumbrance certificate, approved plan, tax receipts, society or
   builder NOC.
3. Bank's legal and technical (valuation) reports.
4. Sanction, then agreement and disbursement (to the seller or builder in stages).

## Loan against property
Lower rates than personal loans, longer tenors, LTV usually 50–70% of market value; used for business or personal
needs.

## Personal loans
Unsecured, short tenor, higher rate; decided mainly on salary, employer and credit score.
"""},
                {"title": "Balance transfer and the tax angle", "minutes": 5, "body": """
## Balance transfer
Moving a loan to a lender with a lower rate. Worth it when the saving over the remaining tenor clearly exceeds
processing fees, legal and valuation charges, and stamp duty on the new mortgage. Floating-rate loans to individuals
carry no foreclosure charge.

## Tax
In the **old regime**, principal repaid on a housing loan falls in the section 123 (old 80C) basket and interest on a
self-occupied house is deductible up to ₹2 lakh. In the **new regime**, interest on a self-occupied house is not
deductible; for a let-out house it still reduces house property income. Compare both regimes before advising.
"""},
            ]},
        ],
        "quiz": [
            ("For a housing loan of ₹50 lakh, the maximum loan-to-value is…", "80%",
             ["90%", "75%", "100%"], "₹30–75 lakh loans can go up to 80% of the property value."),
            ("What does FOIR measure?", "Share of monthly income going to all EMIs",
             ["Property value against the loan", "Credit score", "Interest rate spread"],
             "Fixed obligation to income ratio caps total EMIs as a share of income."),
            ("In the new tax regime, interest on a home loan for a self-occupied house is…", "Not deductible",
             ["Deductible up to ₹2 lakh", "Fully deductible", "Deductible up to ₹1.5 lakh"],
             "That deduction is available only in the old regime."),
            ("Is a foreclosure charge allowed on a floating-rate home loan to an individual?", "No",
             ["Yes, 2%", "Yes, 4%", "Only after 3 years"], "Banks cannot charge foreclosure on floating-rate loans to individuals."),
        ],
    },
]
