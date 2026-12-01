from io import BytesIO

from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.modules.pulse.renderer import watermark_shared_pdf


def sample_pdf() -> bytes:
    buffer = BytesIO()
    doc = canvas.Canvas(buffer, pagesize=A4)
    doc.drawString(72, 760, "Page one")
    doc.showPage()
    doc.drawString(72, 760, "Page two")
    doc.showPage()
    doc.save()
    return buffer.getvalue()


def test_shared_pdf_watermark_is_applied_to_every_page():
    source = sample_pdf()
    watermarked = watermark_shared_pdf(
        source,
        recipient_email="board@example.com",
        share_id="share-123",
        downloaded_at="2026-10-06T16:15:00+00:00",
    )

    assert watermarked != source
    pages = PdfReader(BytesIO(watermarked)).pages
    assert len(pages) == 2
    for page in pages:
        text = page.extract_text()
        assert "Shared with: board@example.com" in text
        assert "Share: share-123" in text
        assert "Downloaded: 2026-10-06T16:15:00+00:00" in text


def test_shared_pdf_watermark_handles_missing_recipient_email():
    source = sample_pdf()
    watermarked = watermark_shared_pdf(
        source,
        recipient_email=None,
        share_id="share-456",
        downloaded_at="2026-10-06T16:20:00+00:00",
    )

    text = PdfReader(BytesIO(watermarked)).pages[0].extract_text()
    assert "Shared with: not-specified" in text
    assert "Share: share-456" in text


def test_watermark_does_not_mutate_source_bytes():
    source = sample_pdf()
    before = bytes(source)

    watermark_shared_pdf(
        source,
        recipient_email="recipient@example.com",
        share_id="share-789",
        downloaded_at="2026-10-06T16:25:00+00:00",
    )

    assert source == before
