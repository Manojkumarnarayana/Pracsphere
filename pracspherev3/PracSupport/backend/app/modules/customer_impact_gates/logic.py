from __future__ import annotations


def evaluate_customer_impact_gate(
    *,
    impacted_customer_count: int,
    customer_impact_percent: float,
    executive_account_count: int,
    communication_ready: bool,
) -> dict:
    material = (
        int(
            impacted_customer_count
        ) >= 10
        or float(
            customer_impact_percent
        ) >= 25.0
        or int(
            executive_account_count
        ) > 0
    )

    allowed = (
        not material
        or communication_ready
    )

    return {
        "allowed": allowed,
        "material_customer_impact": material,
        "communication_ready": bool(
            communication_ready
        ),
        "automatic_customer_contact": False,
        "customer_impact_review_required": material,
    }
