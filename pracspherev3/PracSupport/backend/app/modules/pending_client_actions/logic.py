from __future__ import annotations


def evaluate(
    *,
    actions: list[dict],
) -> dict:
    rows = []

    priority_weight = {
        "critical": 30,
        "high": 20,
        "medium": 10,
        "low": 5,
    }

    for action in actions:
        age = max(
            0,
            int(
                action.get(
                    "age_days",
                    0,
                )
            ),
        )

        overdue = max(
            0,
            int(
                action.get(
                    "overdue_days",
                    0,
                )
            ),
        )

        priority = str(
            action.get(
                "priority",
                "medium",
            )
        ).lower()

        blocks = bool(
            action.get(
                "blocks_delivery",
                False,
            )
        )

        score = min(
            100,
            age
            + overdue * 5
            + priority_weight.get(
                priority,
                10,
            )
            + (25 if blocks else 0),
        )

        rows.append(
            {
                "action_key": action.get("action_key"),
                "priority": priority,
                "age_days": age,
                "overdue_days": overdue,
                "blocks_delivery": blocks,
                "attention_score": score,
            }
        )

    rows.sort(
        key=lambda row: -row["attention_score"]
    )

    return {
        "pending_action_count": len(rows),
        "overdue_action_count": sum(
            1
            for row in rows
            if row["overdue_days"] > 0
        ),
        "delivery_blocking_action_count": sum(
            1
            for row in rows
            if row["blocks_delivery"]
        ),
        "actions": rows,
        "automatic_action_closure": False,
        "automatic_customer_chasing": False,
    }
