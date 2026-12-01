from tests.conftest import unscoped_tables
from app.modules.api_platform.schema import ApiKeyCreate
from app.modules.api_platform.service import _hash_key
from app.modules.commercial.schema import (
    EntitlementCreate,
    SubscriptionPlanCreate,
    UsageQuotaCreate,
)
from app.modules.customer_experience.schema import (
    PortalInviteCreate,
    PortalRegistrationRequest,
)
from app.modules.customer_experience.service import _hash_token
from app.modules.notification_center.schema import (
    NotificationTemplateCreate,
)
from app.modules.tenant_branding.schema import BrandingUpsert
from app.modules.tenancy.scope import TENANT_SCOPED_COLLECTIONS


def test_invitation_schema():
    value = PortalInviteCreate(
        email="customer@example.com",
    )

    assert value.expires_in_days == 7


def test_registration_requires_strong_password_length():
    value = PortalRegistrationRequest(
        invitation_token="x" * 30,
        display_name="Customer User",
        password="abcdefghij",
    )

    assert len(
        value.password
    ) >= 10


def test_customer_token_hash_is_stable():
    token = "psi_test"

    assert _hash_token(
        token
    ) == _hash_token(
        token
    )

    assert _hash_token(
        token
    ) != token


def test_notification_template_schema():
    value = NotificationTemplateCreate(
        key="TEST-TEMPLATE",
        name="Test Template",
        body_template="Hello",
    )

    assert value.channel == "in_app"


def test_entitlement_schema():
    value = EntitlementCreate(
        key="SUPPORT",
        name="Support",
        user_id="user-1",
    )

    assert value.support_level == "standard"


def test_subscription_plan_schema():
    value = SubscriptionPlanCreate(
        key="STARTER",
        name="Starter",
    )

    assert value.currency == "INR"


def test_quota_schema():
    value = UsageQuotaCreate(
        meter_key="api_requests",
        limit=1000,
    )

    assert value.enforcement == "warn"


def test_api_key_hash_is_stable():
    value = "psk_test"

    assert _hash_key(
        value
    ) == _hash_key(
        value
    )

    assert _hash_key(
        value
    ) != value


def test_api_key_schema():
    value = ApiKeyCreate(
        name="Integration",
        scopes=[
            "status.read"
        ],
    )

    assert value.rate_limit_per_hour == 1000


def test_branding_schema():
    value = BrandingUpsert(
        company_name="PracSupport",
    )

    assert value.company_name == "PracSupport"


def test_batch25_collections_tenant_scoped():
    required = {
        "customer_portal_invitations",
        "customer_portal_verification_tokens",
        "customer_password_reset_tokens",
        "customer_portal_bindings",
        "customer_communications",
        "notification_templates",
        "notification_preferences",
        "notification_deliveries",
        "notification_outbox",
        "service_entitlements",
        "service_contracts",
        "subscription_plans",
        "tenant_subscriptions",
        "usage_meter_events",
        "usage_quotas",
        "tenant_branding",
        "api_keys",
        "api_usage_events",
        "api_quota_windows",
    }

    missing = unscoped_tables(required)

    assert not missing, missing