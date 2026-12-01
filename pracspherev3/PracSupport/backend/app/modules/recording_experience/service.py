import math
import os
import shutil
import subprocess
import wave
from datetime import UTC, datetime
from pathlib import Path


from app.modules.devops.service import serialize
from app.modules.recording_media.service import get_recording
from app.modules.tenancy.scope import require_tenant
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.auto_audio_redaction import recording_redaction_jobs
from app.db.tables.recording_experience import recording_bookmarks, recording_redaction_results, recording_waveforms


def _waveform_root():
    path = Path(
        os.getenv(
            "PRACSUPPORT_WAVEFORM_ROOT",
            "data/voice/waveforms",
        )
    )

    path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return path


def _redacted_root():
    path = Path(
        os.getenv(
            "PRACSUPPORT_REDACTED_AUDIO_ROOT",
            "data/voice/redacted",
        )
    )

    path.mkdir(
        parents=True,
        exist_ok=True,
    )

    return path


def _extract_pcm(path: Path):
    if path.suffix.lower() == ".wav":
        return path

    ffmpeg = shutil.which(
        "ffmpeg"
    )

    if not ffmpeg:
        raise RuntimeError(
            "ffmpeg is required for non-WAV waveform generation"
        )

    output = (
        _waveform_root()
        /
        (
            path.stem
            +
            "-waveform.wav"
        )
    )

    completed = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(
                path
            ),
            "-ac",
            "1",
            "-ar",
            "8000",
            str(
                output
            ),
        ],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )

    if completed.returncode != 0:
        raise RuntimeError(
            (
                "ffmpeg waveform conversion failed: "
                +
                completed.stderr[
                    :2000
                ]
            )
        )

    return output


def generate_waveform_points(
    path: Path,
    points: int = 1000,
):
    pcm_path = _extract_pcm(
        path
    )

    with wave.open(
        str(
            pcm_path
        ),
        "rb",
    ) as handle:
        frames = handle.getnframes()
        channels = handle.getnchannels()
        width = handle.getsampwidth()

        if width not in {
            1,
            2,
            4,
        }:
            raise RuntimeError(
                "Unsupported WAV sample width"
            )

        raw = handle.readframes(
            frames
        )

    if not raw:
        return []

    import array

    typecode = {
        1:
            "b",
        2:
            "h",
        4:
            "i",
    }[
        width
    ]

    samples = array.array(
        typecode
    )

    samples.frombytes(
        raw
    )

    if channels > 1:
        samples = array.array(
            typecode,
            samples[
                ::channels
            ],
        )

    chunk = max(
        1,
        math.ceil(
            len(
                samples
            )
            /
            points
        ),
    )

    max_value = float(
        2
        **
        (
            width
            *
            8
            -
            1
        )
    )

    output = []

    for index in range(
        0,
        len(
            samples
        ),
        chunk,
    ):
        window = samples[
            index:
            index
            +
            chunk
        ]

        peak = max(
            (
                abs(
                    int(
                        value
                    )
                )
                for value in window
            ),
            default=
                0,
        )

        output.append(
            min(
                1.0,
                peak
                /
                max_value,
            )
        )

    return output[
        :points
    ]


async def create_waveform(
    recording_id: str,
):
    pg = await current_pg()
    recording, path = await get_recording(
        recording_id,
    )

    points = await __import__(
        "asyncio"
    ).to_thread(
        generate_waveform_points,
        path,
    )

    now = datetime.now(UTC)

    await q.upsert(pg, recording_waveforms, match={
            "recording_id":
                recording_id
        }, set_={
                "points":
                    points,
                "point_count":
                    len(
                        points
                    ),
                "updated_at":
                    now,
            }, set_on_insert={
                "recording_id":
                    recording_id,
                "call_id":
                    recording.get(
                        "call_id"
                    ),
                "created_at":
                    now,
            })

    return serialize(
        await q.get(pg, recording_waveforms, recording_waveforms.c.recording_id == recording_id)
    ) or {}


async def create_bookmark(
    payload,
    actor_id: str,
):
    pg = await current_pg()
    await get_recording(
        payload.recording_id,
    )

    now = datetime.now(UTC)

    result = await q.insert(pg, recording_bookmarks, {
            **payload.model_dump(),
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get_by_id(pg, recording_bookmarks, result["_id"])
    ) or {}


def _filter_expression(
    intervals: list[dict],
):
    expressions = []

    for interval in intervals:
        start = float(
            interval.get(
                "start_seconds",
                0,
            )
        )

        end = float(
            interval.get(
                "end_seconds",
                0,
            )
        )

        if end <= start:
            continue

        expressions.append(
            (
                "volume=enable='between(t,"
                +
                str(
                    start
                )
                +
                ","
                +
                str(
                    end
                )
                +
                ")':volume=0"
            )
        )

    return ",".join(
        expressions
    )


def redact_audio(
    source: Path,
    destination: Path,
    intervals: list[dict],
):
    ffmpeg = shutil.which(
        "ffmpeg"
    )

    if not ffmpeg:
        raise RuntimeError(
            "ffmpeg is required for redacted audio generation"
        )

    expression = _filter_expression(
        intervals
    )

    if not expression:
        raise RuntimeError(
            "No valid redaction intervals supplied"
        )

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    completed = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(
                source
            ),
            "-af",
            expression,
            str(
                destination
            ),
        ],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )

    if completed.returncode != 0:
        raise RuntimeError(
            (
                "ffmpeg redaction failed: "
                +
                completed.stderr[
                    :2000
                ]
            )
        )


async def queue_redaction(
    payload,
    actor_id: str,
):
    await get_recording(
        payload.recording_id,
    )

    pg = await current_pg()
    now = datetime.now(UTC)

    result = await q.insert(pg, recording_redaction_jobs,
        {
            "recording_id":
                payload.recording_id,
            "intervals":
                payload.intervals,
            "state":
                "queued",
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        }
    )

    return serialize(result) or {}


async def process_redaction_job(
    job: dict,
):
    pg = await current_pg()
    principal = require_tenant()

    recording, source = await get_recording(
        job[
            "recording_id"
        ],
    )

    extension = (
        source.suffix
        or
        ".wav"
    )

    destination = (
        _redacted_root()
        /
        principal.tenant_key
        /
        (
            str(
                job[
                    "_id"
                ]
            )
            +
            extension
        )
    )

    await __import__(
        "asyncio"
    ).to_thread(
        redact_audio,
        source,
        destination,
        job.get(
            "intervals",
            [],
        ),
    )

    now = datetime.now(UTC)

    result = await q.insert(pg, recording_redaction_results, {
            "job_id":
                str(
                    job[
                        "_id"
                    ]
                ),
            "recording_id":
                job[
                    "recording_id"
                ],
            "source_path":
                str(
                    source
                ),
            "redacted_path":
                str(
                    destination
                ),
            "intervals":
                job.get(
                    "intervals",
                    [],
                ),
            "created_at":
                now,
        })

    await q.update_one(
        pg,
        recording_redaction_jobs,
        recording_redaction_jobs.c.id == str(job["_id"]),
        set_={
            "state": "completed",
            "result_id": str(result["_id"]),
            "completed_at": now,
            "updated_at": now,
        },
    )

    return serialize(result) or {}


