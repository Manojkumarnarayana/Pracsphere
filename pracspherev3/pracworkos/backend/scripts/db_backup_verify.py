from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from app.modules.database_platform.backup import (
    require_binary,
    verify_backup_hash,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "backup",
    )
    args = parser.parse_args()

    backup = Path(
        args.backup
    ).resolve()

    if not backup.exists():
        raise SystemExit(
            f"Backup not found: {backup}"
        )

    hash_result = verify_backup_hash(
        backup
    )

    pg_restore = require_binary(
        "pg_restore"
    )

    subprocess.run(
        [
            pg_restore,
            "--list",
            str(backup),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    print(
        json.dumps(
            {
                **hash_result,
                "pg_restore_list": "PASSED",
                "backup": str(backup),
            },
            indent=2,
            default=str,
        )
    )


if __name__ == "__main__":
    main()
