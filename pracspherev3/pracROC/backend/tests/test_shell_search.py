import uuid

import pytest
from fastapi import HTTPException

from app.api.v1 import search as api
from app.models.director_kmp_appointment import DirectorKmpAppointment
from app.models.director_kmp_person import DirectorKmpPerson
from app.models.document import Document
from app.models.filing_record import FilingRecord
from shell_testing import (
    make_client,
    make_context,
    make_entity,
    make_session,
    make_tenant,
    make_user,
    utcnow,
)


@pytest.fixture
def db():
    session = make_session()
    try:
        yield session
    finally:
        session.close()


def seed_tenant(db, tenant, label):
    """One of each searchable record, all sharing the word "Zenith"."""

    class Records:
        pass

    r = Records()
    r.client = make_client(db, tenant, f"Zenith Advisory {label}", pan=f"AAAC{label[0]}1234Z")
    r.entity = make_entity(
        db,
        tenant,
        f"Zenith Widgets {label} Private Limited",
        client_id=r.client.id,
        cin=f"U12345TG2020PTC00000{1 if label == 'Alpha' else 2}",
    )
    r.llp = make_entity(
        db, tenant, f"Zenith Partners {label} LLP", entity_type="LLP", llpin=f"AA{label[0]}-1234",
    )
    r.director = DirectorKmpPerson(tenant_id=tenant.id, name=f"Zenith Rao {label}", din=f"0123456{1 if label == 'Alpha' else 2}")
    db.add(r.director)
    db.flush()
    db.add(
        DirectorKmpAppointment(
            tenant_id=tenant.id,
            person_id=r.director.id,
            entity_id=r.entity.id,
            designation="Director",
        )
    )
    r.filing = FilingRecord(
        tenant_id=tenant.id,
        entity_id=r.entity.id,
        filing_category="ANNUAL",
        form_code="AOC-4",
        form_name="Zenith financial statements",
        srn=f"SRN{label.upper()}001",
        submitted_at=utcnow(),
    )
    r.document = Document(
        tenant_id=tenant.id,
        entity_id=r.entity.id,
        name=f"Zenith board resolution {label}.pdf",
        category="RESOLUTION",
    )
    db.add_all([r.filing, r.document])
    db.flush()
    return r


@pytest.fixture
def world(db):
    class World:
        pass

    w = World()
    w.user = make_user(db, "amit@example.com")
    w.alpha = make_tenant(db, "Alpha")
    w.beta = make_tenant(db, "Beta")
    w.alpha_records = seed_tenant(db, w.alpha, "Alpha")
    w.beta_records = seed_tenant(db, w.beta, "Beta")
    db.commit()
    return w


def search(db, tenant, user, q, kinds=None, entity_id=None, limit=5):
    return api.global_search(
        q=q,
        kinds=kinds,
        entity_id=entity_id,
        limit=limit,
        db=db,
        context=make_context(tenant, user),
    )


def ids_by_kind(response):
    return {group.kind: {hit.id for hit in group.items} for group in response.groups}


def all_ids(records):
    return {
        records.client.id,
        records.entity.id,
        records.llp.id,
        records.director.id,
        records.filing.id,
        records.document.id,
    }


# --- tenant scoping -------------------------------------------------------


def test_search_returns_only_the_active_tenants_records(db, world):
    alpha = search(db, world.alpha, world.user, "zenith")
    beta = search(db, world.beta, world.user, "zenith")

    alpha_ids = set().union(*ids_by_kind(alpha).values())
    beta_ids = set().union(*ids_by_kind(beta).values())

    assert alpha_ids == all_ids(world.alpha_records)
    assert beta_ids == all_ids(world.beta_records)
    assert alpha.total == 6

    assert ids_by_kind(alpha) == {
        "clients": {world.alpha_records.client.id},
        "entities": {world.alpha_records.entity.id, world.alpha_records.llp.id},
        "directors": {world.alpha_records.director.id},
        "filings": {world.alpha_records.filing.id},
        "documents": {world.alpha_records.document.id},
    }


@pytest.mark.parametrize(
    "query",
    ["U12345TG2020PTC000002", "AAB-1234", "01234562", "SRNBETA001", "resolution Beta", "Advisory Beta"],
)
def test_another_tenants_identifiers_find_nothing(db, world, query):
    # Every one of these matches a Beta record exactly.
    assert search(db, world.beta, world.user, query).total == 1

    response = search(db, world.alpha, world.user, query)

    assert response.total == 0
    assert response.groups == []


def test_related_entity_names_come_from_the_same_tenant(db, world):
    response = search(db, world.alpha, world.user, "SRNALPHA001")

    (group,) = response.groups
    (hit,) = group.items
    assert hit.entity_name == world.alpha_records.entity.legal_name

    # A filing that (wrongly) references another tenant's entity gets no name.
    stray = FilingRecord(
        tenant_id=world.alpha.id,
        entity_id=world.beta_records.entity.id,
        filing_category="EVENT",
        form_code="DIR-12",
        srn="SRNSTRAY999",
    )
    db.add(stray)
    db.commit()

    (group,) = search(db, world.alpha, world.user, "SRNSTRAY999").groups
    assert group.items[0].entity_name is None


def test_entity_filter_rejects_an_entity_of_another_tenant(db, world):
    with pytest.raises(HTTPException) as rejected:
        search(db, world.alpha, world.user, "zenith", entity_id=world.beta_records.entity.id)
    assert rejected.value.status_code == 400

    with pytest.raises(HTTPException) as missing:
        search(db, world.alpha, world.user, "zenith", entity_id=uuid.uuid4())
    assert missing.value.status_code == 400


# --- matching -------------------------------------------------------------


def test_matches_by_identifier(db, world):
    records = world.alpha_records

    def only_hit(query):
        response = search(db, world.alpha, world.user, query)
        assert response.total == 1, query
        return response.groups[0].items[0]

    by_cin = only_hit("u12345tg2020ptc000001")
    assert (by_cin.kind, by_cin.id) == ("entity", records.entity.id)
    assert (by_cin.identifier_label, by_cin.identifier) == ("CIN", records.entity.cin)

    by_llpin = only_hit("AAA-1234")
    assert (by_llpin.id, by_llpin.identifier_label) == (records.llp.id, "LLPIN")

    by_din = only_hit("01234561")
    assert (by_din.kind, by_din.id, by_din.identifier_label) == ("director", records.director.id, "DIN")

    by_srn = only_hit("srnalpha001")
    assert (by_srn.kind, by_srn.id, by_srn.title) == ("filing", records.filing.id, "AOC-4")

    by_form = only_hit("AOC-4")
    assert by_form.id == records.filing.id

    by_document = only_hit("board resolution")
    assert (by_document.kind, by_document.id) == ("document", records.document.id)


def test_query_must_have_two_characters_after_trimming(db, world):
    for query in ("  ", " a ", "z "):
        with pytest.raises(HTTPException) as rejected:
            search(db, world.alpha, world.user, query)
        assert rejected.value.status_code == 422


def test_wildcards_in_the_query_are_literal(db, world):
    assert search(db, world.alpha, world.user, "%%").total == 0
    assert search(db, world.alpha, world.user, "__").total == 0


def test_per_group_limit_and_has_more(db, world):
    for index in range(4):
        make_client(db, world.alpha, f"Zenith Extra {index}")
    db.commit()

    response = search(db, world.alpha, world.user, "zenith", kinds="clients", limit=3)

    (group,) = response.groups
    assert group.kind == "clients"
    assert len(group.items) == 3
    assert group.has_more is True

    everything = search(db, world.alpha, world.user, "zenith", kinds="clients", limit=10)
    assert len(everything.groups[0].items) == 5
    assert everything.groups[0].has_more is False


def test_names_starting_with_the_query_are_listed_first(db, world):
    make_client(db, world.alpha, "Advisory Zenith Holdings")
    make_client(db, world.alpha, "Zenith Aardvark")
    db.commit()

    response = search(db, world.alpha, world.user, "zenith", kinds="clients")

    assert [hit.title for hit in response.groups[0].items] == [
        "Zenith Aardvark",
        "Zenith Advisory Alpha",
        "Advisory Zenith Holdings",
    ]


def test_kinds_filter(db, world):
    response = search(db, world.alpha, world.user, "zenith", kinds="filings, Documents")

    assert [group.kind for group in response.groups] == ["filings", "documents"]

    with pytest.raises(HTTPException) as rejected:
        search(db, world.alpha, world.user, "zenith", kinds="users")
    assert rejected.value.status_code == 422


def test_entity_filter_narrows_every_group(db, world):
    records = world.alpha_records
    other_entity = make_entity(db, world.alpha, "Zenith Other Private Limited")
    db.add(
        Document(tenant_id=world.alpha.id, entity_id=other_entity.id, name="Zenith other.pdf", category="MISC")
    )
    db.commit()

    response = search(db, world.alpha, world.user, "zenith", entity_id=records.entity.id)

    assert ids_by_kind(response) == {
        "clients": {records.client.id},
        "entities": {records.entity.id},
        "directors": {records.director.id},
        "filings": {records.filing.id},
        "documents": {records.document.id},
    }

    # An entity without a client contributes no client group.
    unlinked = search(db, world.alpha, world.user, "zenith", entity_id=records.llp.id)
    assert ids_by_kind(unlinked) == {"entities": {records.llp.id}}
