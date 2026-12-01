import uuid

from app.services.client_service import next_client_code
from app.services.entity_service import next_entity_code


class CodesSession:
    """Answers the code query with the codes already stored for the tenant."""

    def __init__(self, codes):
        self.codes = codes
        self.statements = []

    def execute(self, statement):
        self.statements.append(statement)
        return self

    def scalars(self):
        return self

    def all(self):
        return self.codes


def test_client_code_format():
    value = f"CLI-{7:05d}"
    assert value == "CLI-00007"


def test_first_codes_start_at_one():
    assert next_entity_code(CodesSession([]), uuid.uuid4()) == "ENT-00001"
    assert next_client_code(CodesSession([]), uuid.uuid4()) == "CLI-00001"


def test_entity_code_skips_past_a_deleted_earlier_entity():
    # ENT-00001 was deleted; counting rows would reissue ENT-00002 and hit the
    # unique index (the Nivah 500 on 2026-10-03).
    assert next_entity_code(CodesSession(["ENT-00002"]), uuid.uuid4()) == "ENT-00003"


def test_codes_use_the_highest_number_not_the_row_count():
    codes = ["CLI-00001", "CLI-00009", "CLI-00004", "IMPORTED-7", None]
    assert next_client_code(CodesSession(codes), uuid.uuid4()) == "CLI-00010"


def test_code_query_is_scoped_to_the_tenant():
    tenant_id = uuid.uuid4()
    db = CodesSession([])
    next_entity_code(db, tenant_id)
    assert tenant_id in db.statements[0].compile().params.values()
