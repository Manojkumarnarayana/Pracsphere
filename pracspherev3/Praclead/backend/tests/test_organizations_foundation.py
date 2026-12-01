from app.crm.organizations.models import (
    Organization,
    OrganizationAddress,
    OrganizationEvent,
)


def test_organization_table():
    assert (
        Organization.__tablename__
        == "organizations"
    )


def test_organization_columns():
    columns = {
        column.name
        for column
        in Organization.__table__.columns
    }

    expected = {
        "id",
        "name",
        "legal_name",
        "organization_type",
        "industry",
        "website",
        "phone",
        "email",
        "gstin",
        "pan",
        "cin",
        "status",
        "description",
        "owner_id",
        "created_at",
        "updated_at",
    }

    assert expected.issubset(
        columns
    )


def test_address_table():
    assert (
        OrganizationAddress.__tablename__
        == "organization_addresses"
    )


def test_timeline_table():
    assert (
        OrganizationEvent.__tablename__
        == "organization_events"
    )