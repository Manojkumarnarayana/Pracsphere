from app.modules.security.schemas import (
    ApprovalPolicyCreate,
    SecurityRoleCreate,
    SecurityUserCreate,
    UserRoleGrant,
)


def test_security_user_contract():
    user = SecurityUserCreate(
        organisation_id="org",
        external_subject="user-subject",
        display_name="Finance User",
        email="finance@example.com",
    )
    assert user.external_subject == "user-subject"


def test_role_contract():
    role = SecurityRoleCreate(
        organisation_id="org",
        code="finance_manager",
        name="Finance Manager",
    )
    assert role.code == "finance_manager"


def test_entity_scoped_role_assignment_contract():
    grant = UserRoleGrant(role_id="role", legal_entity_id="entity")
    assert grant.legal_entity_id == "entity"


def test_approval_policy_defaults_to_prevent_self_approval():
    policy = ApprovalPolicyCreate(
        organisation_id="org",
        code="approve_bill",
        name="Approve Supplier Bill",
        resource_type="payables.bill",
        action="approve",
        required_permission_code="payables.approve",
    )
    assert policy.prevent_self_approval is True
