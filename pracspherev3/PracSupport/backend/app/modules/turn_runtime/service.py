import asyncio
import os
import platform
import shutil
import socket
import subprocess
from datetime import UTC, datetime

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, update_args
from app.db.tables.turn_runtime import turn_health_checks, turn_runtime_actions, turn_runtime_profiles


def _apply_enabled():
    return os.getenv(
        "PRACSUPPORT_TURN_RUNTIME_APPLY_ENABLED",
        "false",
    ).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


async def upsert_profile(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, turn_runtime_profiles, match=match_of({
            "key":
                payload.key.upper()
        }), **update_args(turn_runtime_profiles, {
            "$set": {
                **payload.model_dump(),
                "key":
                    payload.key.upper(),
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        }))

    return serialize(
        await q.get(pg, turn_runtime_profiles, *conds(turn_runtime_profiles, {
                "key":
                    payload.key.upper()
            }))
    ) or {}


def _detect_platform(profile: dict):
    configured = profile.get(
        "platform",
        "auto",
    )

    if configured != "auto":
        return configured

    if os.name == "nt":
        return "windows_service"

    if shutil.which(
        "systemctl"
    ):
        return "systemd"

    return "process"


def _run_command(command: list[str], timeout: int = 30):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )

    return {
        "returncode":
            result.returncode,
        "stdout":
            result.stdout[
                :10000
            ],
        "stderr":
            result.stderr[
                :10000
            ],
    }


async def tcp_health(profile: dict):
    host = profile.get(
        "health_host",
        "127.0.0.1",
    )

    port = int(
        profile.get(
            "health_port",
            3478,
        )
    )

    def _probe():
        with socket.create_connection(
            (
                host,
                port,
            ),
            timeout=3,
        ):
            return True

    try:
        await asyncio.to_thread(
            _probe
        )
        healthy = True
        error = None
    except Exception as exc:
        healthy = False
        error = str(
            exc
        )

    return {
        "healthy":
            healthy,
        "host":
            host,
        "port":
            port,
        "error":
            error,
    }


async def execute_action(profile_key: str, action: str, actor_id: str):
    pg = await current_pg()
    profile = await q.get(pg, turn_runtime_profiles, *conds(turn_runtime_profiles, {
            "key":
                profile_key.upper(),
            "active":
                True,
        }))

    if profile is None:
        raise ValueError(
            "Active TURN runtime profile not found"
        )

    now = datetime.now(UTC)

    if action == "health":
        result = await tcp_health(
            profile
        )

    else:
        runtime = _detect_platform(
            profile
        )

        if action in {
            "start",
            "stop",
            "restart",
        } and not _apply_enabled():
            raise RuntimeError(
                "TURN runtime changes require PRACSUPPORT_TURN_RUNTIME_APPLY_ENABLED=true"
            )

        if runtime == "systemd":
            service_name = profile.get(
                "service_name",
                "coturn",
            )

            systemd_action = (
                "status"
                if action == "status"
                else action
            )

            command = [
                "systemctl",
                systemd_action,
                service_name,
            ]

            result = await asyncio.to_thread(
                _run_command,
                command,
                30,
            )

        elif runtime == "windows_service":
            service_name = profile.get(
                "service_name",
                "coturn",
            )

            if action == "status":
                command = [
                    "sc.exe",
                    "query",
                    service_name,
                ]
            elif action == "restart":
                stop_result = await asyncio.to_thread(
                    _run_command,
                    [
                        "sc.exe",
                        "stop",
                        service_name,
                    ],
                    30,
                )

                start_result = await asyncio.to_thread(
                    _run_command,
                    [
                        "sc.exe",
                        "start",
                        service_name,
                    ],
                    30,
                )

                result = {
                    "stop":
                        stop_result,
                    "start":
                        start_result,
                }

                command = None
            else:
                command = [
                    "sc.exe",
                    action,
                    service_name,
                ]

            if command:
                result = await asyncio.to_thread(
                    _run_command,
                    command,
                    30,
                )

        else:
            executable = profile.get(
                "executable_path"
            ) or shutil.which(
                "turnserver"
            )

            if not executable:
                raise RuntimeError(
                    "turnserver executable not found"
                )

            if action == "status":
                result = {
                    "runtime":
                        "process",
                    "executable":
                        executable,
                    "note":
                        "Direct-process status is limited; use health probe for authoritative reachability.",
                }

            elif action == "start":
                config_path = profile[
                    "config_path"
                ]

                process = subprocess.Popen(
                    [
                        executable,
                        "-c",
                        config_path,
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=(
                        subprocess.CREATE_NEW_PROCESS_GROUP
                        if os.name == "nt"
                        else 0
                    ),
                )

                result = {
                    "pid":
                        process.pid,
                    "started":
                        True,
                }

            else:
                raise RuntimeError(
                    "Direct process mode supports start/status only; use a service manager for stop/restart."
                )

    await q.insert(pg, turn_runtime_actions, {
            "profile_key":
                profile[
                    "key"
                ],
            "action":
                action,
            "result":
                result,
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    if action == "health":
        await q.insert(pg, turn_health_checks, {
                "profile_key":
                    profile[
                        "key"
                    ],
                **result,
                "created_at":
                    now,
            })

    return {
        "profile_key":
            profile[
                "key"
            ],
        "action":
            action,
        "result":
            result,
    }

