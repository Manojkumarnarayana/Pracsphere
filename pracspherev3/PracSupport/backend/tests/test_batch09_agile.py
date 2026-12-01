from app.modules.delivery.agile.schema import (
    BacklogRankInput,
    BoardCreate,
    DependencyCreate,
    ReleaseCreate,
    SprintCreate,
)


def test_board_schema():
    board = BoardCreate(
        name="PRAC Scrum Board",
        board_type="scrum",
    )

    assert board.board_type == "scrum"
    assert board.active is True


def test_sprint_schema():
    sprint = SprintCreate(
        name="Sprint 1",
        goal="Ship Agile foundation",
    )

    assert sprint.name == "Sprint 1"


def test_backlog_rank_schema():
    ranking = BacklogRankInput(
        ordered_keys=[
            "PRAC-1",
            "PRAC-2",
        ]
    )

    assert ranking.ordered_keys[0] == "PRAC-1"


def test_release_schema():
    release = ReleaseCreate(
        name="PracSupport 1.0",
        version="v1.0.0",
    )

    assert release.status == "planned"


def test_dependency_schema():
    dependency = DependencyCreate(
        source_key="PRAC-10",
        target_key="PRAC-11",
        dependency_type="blocks",
    )

    assert dependency.dependency_type == "blocks"