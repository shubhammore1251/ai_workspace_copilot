from types import SimpleNamespace

from app.services.ticket_workflow_service import update_stage


def test_update_stage_persists_status_description_and_timestamps():
    run = SimpleNamespace(stages=[{
        "key": "human_review",
        "label": "Human review",
        "status": "pending",
        "started_at": None,
        "completed_at": None,
        "description": "Waiting",
    }])

    update_stage(run, "human_review", "awaiting_review", "Waiting for reviewer decision.")

    stage = run.stages[0]
    assert stage["status"] == "awaiting_review"
    assert stage["description"] == "Waiting for reviewer decision."
    assert stage["started_at"] is not None
    assert stage["completed_at"] is None
