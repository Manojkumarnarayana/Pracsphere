from datetime import date

import pytest

from app.services.tally_service import tally_service
from app.tally.request_log import TallyRequestLog


@pytest.mark.asyncio
async def test_master_and_voucher_browsing_reuses_request_parser_pipeline(monkeypatch):
    async def fake_post(xml: str, *, live: bool = False) -> str:
        if "PracSync Ledgers" in xml:
            return "<ENVELOPE><LEDGER NAME='Cash'><PARENT>Cash-in-Hand</PARENT></LEDGER></ENVELOPE>"
        if "PracSync Groups" in xml:
            return "<ENVELOPE><GROUP NAME='Assets'><PARENT>Primary</PARENT></GROUP></ENVELOPE>"
        if "PracSync Stock Items" in xml:
            return "<ENVELOPE><STOCKITEM NAME='Widget'><BASEUNITS>Nos</BASEUNITS></STOCKITEM></ENVELOPE>"
        if "PracSync Sync Vouchers" in xml:
            return """<ENVELOPE><VOUCHER VCHTYPE='Sales'><DATE>20260801</DATE>
                <VOUCHERNUMBER>S-1</VOUCHERNUMBER><PARTYLEDGERNAME>Acme</PARTYLEDGERNAME>
                <MASTERID>42</MASTERID></VOUCHER></ENVELOPE>"""
        raise AssertionError("Unexpected XML request")

    monkeypatch.setattr("app.services.tally_service.tally_client.post_xml", fake_post)
    masters = await tally_service.masters("Alpha")
    vouchers = await tally_service.vouchers("Alpha", date(2026, 8, 1), date(2026, 8, 31))
    assert masters["ledgers"][0]["name"] == "Cash"
    assert masters["groups"][0]["name"] == "Assets"
    assert masters["stock_items"][0]["name"] == "Widget"
    assert vouchers[0]["voucher_number"] == "S-1"


def test_tally_request_log_is_bounded_and_company_filtered():
    log = TallyRequestLog(max_entries=2)
    for company in ("Alpha", "Beta", "Alpha"):
        log.add(
            url="http://127.0.0.1:9000",
            request_xml=f"<SVCURRENTCOMPANY>{company}</SVCURRENTCOMPANY>",
            response_xml="<ENVELOPE />",
            status_code=200,
            duration_ms=1,
        )
    rows = log.list(company="Alpha", limit=10)
    assert len(rows) == 1
    assert rows[0]["company"] == "Alpha"
