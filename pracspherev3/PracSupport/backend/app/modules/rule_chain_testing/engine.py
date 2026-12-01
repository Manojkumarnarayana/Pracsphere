def run_test_case(*, actual: dict, expected: dict) -> dict:
    fields = ["matched_rules", "suppressed_rules", "targets", "final_disposition", "loop_detected"]
    differences = {field: {"expected": expected.get(field), "actual": actual.get(field)} for field in fields if actual.get(field) != expected.get(field)}
    return {"state": "PASS" if not differences else "FAIL", "differences": differences, "simulation_only": True, "downstream_actions_executed": False}
