# PracCMA (contract 28, 2026-11-16)

PracCMA prepares CMA data for bank loans. It reads PracROC's company master for a report's company details (name, entity type
mapped to the CMA's constitution, registered office) through the same feed PracFinancials uses: `GET /api/int/companies?cin=&party_id=`
(`app/platform/companies_feed.py`), `X-Prac-Service-Key` with scope `companies` and `X-Prac-Tenant` (this firm). Nothing changes in
PracROC: register PracCMA's key in `SERVICE_KEYS` (`praccma:<sha256>:companies`) and give the key to PracCMA as `PRACROC_SERVICE_KEY`.
PracCMA shows the values against the report's own and applies them only when a person saves; it never writes here.
