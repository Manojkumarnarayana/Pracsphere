import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api.v1.ai_compliance import list_tenant_messages, review_message
from app.api.v1.ai_drafting import update_version
from app.api.v1.ai_extraction import update_field
from app.api.v1.integrations import list_tenant_runs, update_integration
from app.api.v1.mca_integration import update_connection
from app.models.ai_compliance_history import AiComplianceHistory
from app.models.ai_drafting_history import AiDraftingHistory
from app.models.ai_extraction_history import AiExtractionHistory
from app.schemas.ai_compliance import AiComplianceMessageUpdate
from app.schemas.ai_drafting import AiDraftingVersionUpdate
from app.schemas.ai_extraction import AiExtractionFieldUpdate
from app.schemas.integrations import (
    MASKED_REFERENCE,
    IntegrationConnectionRead,
    IntegrationConnectionUpdate,
)
from app.schemas.mca_integration import McaConnectionRead, McaConnectionUpdate
from tests.access_slice_fakes import FakeSession, make_context, params, sql


# --- AI output stays behind an audited human review ------------------------


def test_accepting_an_extracted_field_records_reviewer_and_history():
    context = make_context()
    field = SimpleNamespace(
        id=uuid.uuid4(),
        job_id=uuid.uuid4(),
        field_key="cin",
        review_status="PENDING",
        reviewer_reference=None,
        corrected_value=None,
    )
    db = FakeSession([[field]])

    update_field(field.id, AiExtractionFieldUpdate(review_status="accepted"), db=db, context=context)

    assert field.review_status == "ACCEPTED"
    assert field.reviewer_reference == str(context.user.id)
    history = db.added_of(AiExtractionHistory)[0]
    assert history.tenant_id == context.tenant.id
    assert history.job_id == field.job_id
    assert history.event_type == "FIELD_REVIEWED"
    assert (history.from_status, history.to_status) == ("PENDING", "ACCEPTED")
    assert history.related_reference_id == str(field.id)


def test_correcting_a_field_without_a_decision_writes_no_review_history():
    field = SimpleNamespace(
        id=uuid.uuid4(),
        job_id=uuid.uuid4(),
        field_key="cin",
        review_status="PENDING",
        reviewer_reference=None,
        corrected_value=None,
    )
    db = FakeSession([[field]])

    update_field(
        field.id,
        AiExtractionFieldUpdate(corrected_value="U74999MH2018PTC123456", review_status=None),
        db=db,
        context=make_context(),
    )

    assert field.corrected_value == "U74999MH2018PTC123456"
    assert field.review_status == "PENDING"
    assert db.added_of(AiExtractionHistory) == []


def test_field_review_is_tenant_scoped_and_admin_only():
    context = make_context()
    db = FakeSession([[]])

    with pytest.raises(HTTPException) as missing:
        update_field(uuid.uuid4(), AiExtractionFieldUpdate(review_status="ACCEPTED"), db=db, context=context)

    assert missing.value.status_code == 404
    assert context.tenant.id in params(db.statements[0])

    with pytest.raises(HTTPException) as denied:
        update_field(
            uuid.uuid4(),
            AiExtractionFieldUpdate(review_status="ACCEPTED"),
            db=FakeSession([]),
            context=make_context(role="member"),
        )

    assert denied.value.status_code == 403


def test_approving_a_draft_version_records_reviewer_and_history():
    context = make_context()
    version = SimpleNamespace(
        id=uuid.uuid4(),
        job_id=uuid.uuid4(),
        version_number=2,
        status="GENERATED",
        reviewer_reference=None,
    )
    db = FakeSession([[version]])

    update_version(version.id, AiDraftingVersionUpdate(status="approved"), db=db, context=context)

    assert version.status == "APPROVED"
    assert version.reviewer_reference == str(context.user.id)
    history = db.added_of(AiDraftingHistory)[0]
    assert history.event_type == "DRAFT_VERSION_STATUS_CHANGED"
    assert (history.from_status, history.to_status) == ("GENERATED", "APPROVED")
    assert history.job_id == version.job_id


def test_message_review_keeps_the_original_text_and_writes_history():
    context = make_context()
    message = SimpleNamespace(
        id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        message_text="Original assistant answer",
        review_status="PENDING",
        reviewer_reference=None,
        reviewer_feedback=None,
        corrected_message_text=None,
    )
    db = FakeSession([[message]])

    review_message(
        message.id,
        AiComplianceMessageUpdate(review_status="rejected", reviewer_feedback="Wrong section cited"),
        db=db,
        context=context,
    )

    # The review schema has no way to change the stored answer.
    assert "message_text" not in AiComplianceMessageUpdate.model_fields
    assert message.message_text == "Original assistant answer"
    assert message.review_status == "REJECTED"
    assert message.reviewer_reference == str(context.user.id)
    history = db.added_of(AiComplianceHistory)[0]
    assert history.event_type == "MESSAGE_REVIEWED"
    assert history.session_id == message.session_id
    assert (history.from_status, history.to_status) == ("PENDING", "REJECTED")


def test_message_review_requires_admin_and_tenant_scope():
    with pytest.raises(HTTPException) as denied:
        review_message(
            uuid.uuid4(),
            AiComplianceMessageUpdate(review_status="ACCEPTED"),
            db=FakeSession([]),
            context=make_context(role="member"),
        )

    assert denied.value.status_code == 403

    context = make_context()
    db = FakeSession([[]])

    with pytest.raises(HTTPException) as missing:
        review_message(
            uuid.uuid4(),
            AiComplianceMessageUpdate(review_status="ACCEPTED"),
            db=db,
            context=context,
        )

    assert missing.value.status_code == 404
    assert "ai_compliance_messages.tenant_id" in sql(db.statements[0])
    assert context.tenant.id in params(db.statements[0])


def test_tenant_message_listing_is_scoped_and_limited():
    context = make_context()
    db = FakeSession([[]])

    list_tenant_messages(role="assistant", review_status="pending", limit=25, db=db, context=context)

    query = sql(db.statements[0])
    values = list(params(db.statements[0]))
    assert "ai_compliance_messages.tenant_id" in query
    assert context.tenant.id in values
    assert "ASSISTANT" in values and "PENDING" in values and 25 in values


# --- connection secrets are write-only ------------------------------------


def make_integration(**overrides):
    values = dict(
        id=uuid.uuid4(),
        integration_code="TALLY",
        integration_name="Tally",
        integration_type="ACCOUNTING",
        provider_name="Tally",
        base_url=None,
        api_version=None,
        credential_reference="vault://tally/prod-secret",
        oauth_connection_reference=None,
        webhook_reference="whsec_live_123",
        scopes_json=None,
        config_json=None,
        status="CONNECTED",
        enabled=True,
        last_connected_at=None,
        last_sync_at=None,
        next_sync_at=None,
        owner_reference=None,
        error_message=None,
        notes=None,
    )
    values.update(overrides)
    return SimpleNamespace(**values)


def test_integration_responses_mask_connection_references():
    body = IntegrationConnectionRead.model_validate(make_integration()).model_dump_json()

    assert "vault://tally/prod-secret" not in body
    assert "whsec_live_123" not in body

    dumped = IntegrationConnectionRead.model_validate(make_integration()).model_dump()
    assert dumped["credential_reference"] == MASKED_REFERENCE
    assert dumped["webhook_reference"] == MASKED_REFERENCE
    # An unset reference stays empty so the UI can tell "configured" from "not configured".
    assert dumped["oauth_connection_reference"] is None


def test_integration_update_ignores_the_mask_echoed_back():
    integration = make_integration()
    db = FakeSession([[integration]])

    update_integration(
        integration.id,
        IntegrationConnectionUpdate(
            credential_reference=MASKED_REFERENCE,
            integration_name="Tally Prime",
        ),
        db=db,
        context=make_context(),
    )

    assert integration.credential_reference == "vault://tally/prod-secret"
    assert integration.integration_name == "Tally Prime"


def test_integration_update_can_still_replace_a_reference():
    integration = make_integration()
    db = FakeSession([[integration]])

    update_integration(
        integration.id,
        IntegrationConnectionUpdate(credential_reference="vault://tally/rotated"),
        db=db,
        context=make_context(),
    )

    assert integration.credential_reference == "vault://tally/rotated"


def test_tenant_run_listing_is_scoped_and_limited():
    context = make_context()
    db = FakeSession([[]])

    list_tenant_runs(run_status="failed", limit=40, db=db, context=context)

    query = sql(db.statements[0])
    values = list(params(db.statements[0]))
    assert "integration_runs.tenant_id" in query
    assert context.tenant.id in values
    assert "FAILED" in values and 40 in values


def make_mca_connection():
    return SimpleNamespace(
        id=uuid.uuid4(),
        provider_name="MCA V3",
        environment="PRODUCTION",
        connection_type="API",
        active=True,
        account_label="Firm account",
        external_account_reference="mca-user-0042",
        configuration_reference="vault://mca/prod",
        notes=None,
    )


def test_mca_connection_responses_mask_credentials():
    connection = make_mca_connection()

    body = McaConnectionRead.model_validate(connection).model_dump_json()

    assert "mca-user-0042" not in body
    assert "vault://mca/prod" not in body
    assert "Firm account" in body


def test_mca_connection_update_ignores_the_mask_and_null_active():
    connection = make_mca_connection()
    db = FakeSession([[connection]])

    update_connection(
        connection.id,
        McaConnectionUpdate(configuration_reference=MASKED_REFERENCE, active=None, account_label="Renamed"),
        db=db,
        context=make_context(),
    )

    assert connection.configuration_reference == "vault://mca/prod"
    assert connection.active is True
    assert connection.account_label == "Renamed"
