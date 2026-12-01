import pytest
from pathlib import Path

from app.services.sbi_statement_parser import parse_sbi_statement_pdf

SAMPLE_PDF = (
    Path(__file__).resolve().parents[2]
    / "testdata"
    / "XXXXXX53698_01-04-2024 To 31-03-2025_R1GFUV2L_unlocked.pdf"
)


@pytest.mark.skipif(not SAMPLE_PDF.exists(), reason="Sample SBI PDF not present")
def test_parse_sbi_statement_sample_pdf() -> None:
    content = SAMPLE_PDF.read_bytes()
    result = parse_sbi_statement_pdf(content, filename=SAMPLE_PDF.name)

    assert result.account_number == "33673453698"
    assert result.ifsc == "SBIN0001924"
    assert result.statement_period == "01-04-2024 to 31-03-2025"
    assert result.opening_balance == "3,095.35CR"
    assert result.closing_balance == "246.35CR"
    assert result.cleared_balance == "72.35CR"
    assert result.transaction_count == 1501
    assert result.transactions[0].credit == "50.00"
    assert result.transactions[0].balance == "3,145.35CR"
