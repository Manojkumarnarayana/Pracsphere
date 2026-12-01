"""FU7 demo: seed a THROWAWAY database with the AssetTiger test data of 16-11-2026 and the same events (check out, lease, broken + repair,
sale, maintenance, warranty, licence, insurance, reservation), then print the header-mode subject and ids to open PracAssets with.

    cd backend; $env:PRACFINANCE_DATABASE_URL="postgresql+asyncpg://...THROWAWAY..."; $env:PRACFINANCE_AUTH_MODE="header"
    .venv\\Scripts\\python -m scripts.seed_fu7_assettiger_demo

Never point it at the dev or live database. The same data as CSVs for Tracking setup > Import: testdata/pracassets-assettiger/.
"""
import asyncio
import json

import tests.test_fu7_tracking_api as T

async def main():
    ctx = await T.make_ctx()
    scope = {"organisation_id": ctx["organisation_id"], "legal_entity_id": ctx["legal_entity_id"]}
    le = {"legal_entity_id": ctx["legal_entity_id"]}
    async with T.client(ctx) as c:
        ids = await T._load_test_data(c, ctx)
        a = ids["assets"]
        async def ok(r):
            r = await r
            assert r.status_code in (200, 201), r.text
            return r.json()
        await ok(c.post(f"/{a['AT-T001']}/track", json={"kind": "check_out", "event_date": "2026-11-16", "due_on": "2026-11-30", "person_id": ids["priya"]["id"], "note": "Field audit (test)"}))
        await ok(c.post(f"/{a['AT-T004']}/track", json={"kind": "lease", "event_date": "2026-11-01", "due_on": "2026-11-20", "customer_id": ids["kiran"]["id"], "amount": "45000"}))
        await ok(c.post(f"/{a['AT-T002']}/track", json={"kind": "broken", "event_date": "2026-11-10", "note": "Leg cracked"}))
        await ok(c.post(f"/{a['AT-T002']}/track", json={"kind": "repair", "event_date": "2026-11-12", "party": "Featherlite service", "amount": "3500"}))
        await ok(c.patch(f"/{a['AT-T006']}/tracking-info", json={"itc_claimed": "9915.25"}))
        await ok(c.post(f"/{a['AT-T006']}/track", json={"kind": "sell", "event_date": "2026-09-30", "amount": "40000", "party": "Scrap buyer (test)"}))
        await ok(c.post(f"/{a['AT-T003']}/maintenances", json={"title": "Preventive maintenance (test)", "due_date": "2026-11-20", "maintained_by": "Ace service (test)", "repeat_every": 3, "repeat_unit": "month"}))
        await ok(c.post(f"/{a['AT-T001']}/warranties", json={"provider": "Dell", "starts_on": "2026-04-10", "length_months": 12}))
        await ok(c.post("/tracking/contracts", json={**scope, "kind": "software_licence", "title": "Tally Prime Gold", "vendor": "Tally Solutions", "start_date": "2026-04-01", "end_date": "2026-12-01", "total_seats": 1, "asset_ids": [a["AT-T005"]]}))
        await ok(c.post("/tracking/insurances", json={**scope, "title": "Fire and special perils", "insurer": "New India Assurance (test)", "policy_no": "FSP-T-001", "sum_insured": "1000000", "premium": "11800", "start_date": "2026-04-01", "end_date": "2026-12-10", "asset_ids": [a["AT-T003"], a["AT-T002"]]}))
        await ok(c.post(f"/{a['AT-T001']}/reservations", json={"start_date": "2026-11-18", "end_date": "2026-11-19", "person_id": ids["ravi"]["id"]}))
        dash = await ok(c.get("/tracking/dashboard", params={**le, "as_of": "2026-11-16"}))
    print(json.dumps({"subject": ctx["subject"], "organisation_id": ctx["organisation_id"], "legal_entity_id": ctx["legal_entity_id"], "dashboard": {k: dash[k] for k in ("active_assets", "value_of_assets", "purchases_in_fy", "net_book_value")}, "laptop": a["AT-T001"]}))

asyncio.run(main())
