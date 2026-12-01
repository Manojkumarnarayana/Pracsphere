from __future__ import annotations

import argparse
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from app.modules.database_platform.backup import (
    command_version,
    connection_args,
    parse_postgresql_url,
    postgres_subprocess_env,
    require_binary,
    write_manifest,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--database-url",
        # The owner: pg_dump as the RLS-bound runtime role would miss (or refuse) tenant rows.
        default=os.getenv("MIGRATION_DATABASE_URL") or os.getenv("DATABASE_URL"),
    )
    parser.add_argument(
        "--output-dir",
        default="../backups/database",
    )
    args = parser.parse_args()

    if not args.database_url:
        raise SystemExit(
            "DATABASE_URL is required"
        )

    info = parse_postgresql_url(
        args.database_url
    )

    output_dir = Path(
        args.output_dir
    ).resolve()
    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = datetime.now(UTC).strftime(
        "%Y%m%dT%H%M%SZ"
    )
    safe_db = "".join(
        char
        if char.isalnum() or char in "-_"
        else "_"
        for char in info.database
    )
    backup_path = output_dir / (
        f"{safe_db}-{timestamp}.dump"
    )

    if backup_path.exists():
        raise SystemExit(
            f"Refusing to overwrite: {backup_path}"
        )

    pg_dump = require_binary(
        "pg_dump"
    )

    command = [
        pg_dump,
        *connection_args(info),
        "--format=custom",
        "--compress=6",
        "--no-owner",
        "--no-privileges",
        "--file",
        str(backup_path),
    ]

    subprocess.run(
        command,
        check=True,
        env=postgres_subprocess_env(
            info
        ),
    )

    manifest = write_manifest(
        backup_path=backup_path,
        info=info,
        pg_dump_version=command_version(
            pg_dump
        ),
    )

    print(
        f"Backup created: {backup_path}"
    )
    print(
        f"Manifest: {manifest}"
    )


if __name__ == "__main__":
    main()
