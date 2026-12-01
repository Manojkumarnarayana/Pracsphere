from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path

from app.modules.database_platform.backup import (
    connection_args,
    parse_postgresql_url,
    postgres_subprocess_env,
    require_binary,
    verify_backup_hash,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "backup",
    )
    parser.add_argument(
        "--target-url",
        default=os.getenv(
            "RESTORE_DATABASE_URL"
        ),
    )
    parser.add_argument(
        "--confirm-database",
        required=True,
    )
    parser.add_argument(
        "--clean",
        action="store_true",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=2,
    )
    args = parser.parse_args()

    if not args.target_url:
        raise SystemExit(
            "RESTORE_DATABASE_URL or --target-url is required"
        )

    backup = Path(
        args.backup
    ).resolve()

    if not backup.exists():
        raise SystemExit(
            f"Backup not found: {backup}"
        )

    info = parse_postgresql_url(
        args.target_url
    )

    if args.confirm_database != info.database:
        raise SystemExit(
            "--confirm-database must exactly match the target database"
        )

    if args.jobs < 1 or args.jobs > 16:
        raise SystemExit(
            "--jobs must be between 1 and 16"
        )

    verify_backup_hash(
        backup
    )

    pg_restore = require_binary(
        "pg_restore"
    )

    command = [
        pg_restore,
        *connection_args(info),
        "--no-owner",
        "--no-privileges",
        "--exit-on-error",
        "--jobs",
        str(args.jobs),
    ]

    if args.clean:
        command.extend(
            [
                "--clean",
                "--if-exists",
            ]
        )

    command.append(
        str(backup)
    )

    print(
        f"Restoring into database: "
        f"{info.database}@{info.host}:{info.port}"
    )

    subprocess.run(
        command,
        check=True,
        env=postgres_subprocess_env(
            info
        ),
    )

    print(
        "Restore command completed successfully."
    )


if __name__ == "__main__":
    main()
