from app.modules.office_core.constants import (
    CLIENT_RECORD_TYPE,
    PROJECT_RECORD_TYPE,
    TICKET_RECORD_TYPE,
    JOB_RECORD_TYPE,
    TASK_RECORD_TYPE,
    TaskStatus,
    WorkPriority,
)
from app.modules.office_core.schemas import ClientCreate, TaskCreate
from app.modules.office_core.service import reference_code


def test_reference_codes():
    assert reference_code("CLI").startswith("CLI-")
    assert reference_code("PRJ").startswith("PRJ-")
    assert reference_code("TKT").startswith("TKT-")
    assert reference_code("JOB").startswith("JOB-")
    assert reference_code("TSK").startswith("TSK-")


def test_record_types():
    assert CLIENT_RECORD_TYPE == "office.client"
    assert PROJECT_RECORD_TYPE == "office.project"
    assert TICKET_RECORD_TYPE == "office.service_ticket"
    assert JOB_RECORD_TYPE == "office.job"
    assert TASK_RECORD_TYPE == "office.task"


def test_schema_defaults():
    client = ClientCreate(name="  ACME   Client ")
    task = TaskCreate(title="Prepare filing")
    assert client.name == "ACME Client"
    assert task.priority is WorkPriority.NORMAL
    assert TaskStatus.DONE.value == "DONE"
