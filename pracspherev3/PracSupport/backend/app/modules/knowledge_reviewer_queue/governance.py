def publish_handoff_state(*, duplicate_review_complete: bool, reviewer_decision: str) -> dict:
    ready = duplicate_review_complete and reviewer_decision == "approved"
    return {"publish_handoff_ready": ready, "automatic_publish": False, "existing_governed_publish_workflow_required": ready}
