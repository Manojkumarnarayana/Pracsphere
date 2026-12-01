from app.modules.office_core.constants import WorkPriority
from app.modules.office_library.schemas import DocumentRequirementCreate, JobCardCreate, TicketTemplateCreate
from app.modules.office_library.service import library_code


def test_library_code_prefixes() -> None:
    assert library_code("SVC").startswith("SVC-")
    assert library_code("TT").startswith("TT-")
    assert library_code("JC").startswith("JC-")
    assert library_code("DOC").startswith("DOC-")


def test_job_card_checklist_normalization() -> None:
    payload = JobCardCreate(
        name="GST Filing",
        title_template="Prepare GST filing",
        checklist=[" Collect invoices ", "Collect invoices", "", "Review ledger"],
    )
    assert payload.checklist == ["Collect invoices", "Review ledger"]


def test_template_priority_default() -> None:
    payload = TicketTemplateCreate(name="Client Request", title_template="Client Request")
    assert payload.default_priority is WorkPriority.NORMAL


def test_document_requirement_is_required_by_default() -> None:
    payload = DocumentRequirementCreate(name="PAN copy", document_type="PAN")
    assert payload.is_required is True
