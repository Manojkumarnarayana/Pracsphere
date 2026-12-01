from __future__ import annotations


def evaluate(
    *,
    employees: list[dict],
) -> dict:
    rows = []

    for employee in employees:
        employee_id = str(
            employee.get("employee_id", "")
        ).strip()

        if not employee_id:
            continue

        availability = max(
            0.0,
            min(
                100.0,
                float(employee.get("available_percent", 0.0)),
            ),
        )

        bench_days = max(
            0,
            int(employee.get("bench_days", 0)),
        )

        if availability >= 75 and bench_days >= 30:
            risk = "HIGH"
        elif availability >= 50 or bench_days >= 15:
            risk = "MEDIUM"
        else:
            risk = "LOW"

        rows.append(
            {
                "employee_id": employee_id,
                "available_percent": round(availability, 2),
                "bench_days": bench_days,
                "skill_tags": list(
                    employee.get("skill_tags", [])
                ),
                "bench_risk": risk,
            }
        )

    rows.sort(
        key=lambda row: (
            row["bench_risk"] != "HIGH",
            row["bench_risk"] != "MEDIUM",
            -row["bench_days"],
        )
    )

    return {
        "bench_employee_count": len(rows),
        "high_risk_bench_count": sum(
            1
            for row in rows
            if row["bench_risk"] == "HIGH"
        ),
        "employees": rows,
        "automatic_staffing_assignment": False,
    }
