from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def main() -> None:
    backend = Path(__file__).resolve().parents[1]
    config = Config(
        str(backend / "alembic.ini")
    )
    script = ScriptDirectory.from_config(
        config
    )

    heads = script.get_heads()

    if len(heads) != 1:
        print(
            f"Expected exactly one Alembic head, found "
            f"{len(heads)}: {heads}"
        )
        raise SystemExit(1)

    revisions = list(
        script.walk_revisions()
    )

    revision_ids = {
        item.revision
        for item in revisions
    }

    duplicates = (
        len(revision_ids)
        != len(revisions)
    )

    if duplicates:
        print("Duplicate Alembic revision IDs detected.")
        raise SystemExit(1)

    print(
        f"Alembic graph PASSED. "
        f"Head={heads[0]}, revisions={len(revisions)}"
    )


if __name__ == "__main__":
    main()
