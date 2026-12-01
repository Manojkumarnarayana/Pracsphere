"""Tables of `auto_audio_redaction` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `automatic_redaction_policies`, `automatic_redaction_runs`, `recording_redaction_jobs`, `speech_transcript_segments`, `voice_recordings`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


automatic_redaction_policies = doc_table(
    "automatic_redaction_policies",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("key", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_automatic_redaction_policies_tenant_id_key", 'tenant_id', 'key', unique=True),
)

automatic_redaction_runs = doc_table(
    "automatic_redaction_runs",
    Column("call_id", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("interval_count", Int),
    Column("policy_key", Str),
    Column("recording_id", Str),
    Index("ix_automatic_redaction_runs_tenant_id_recording_id_created_at", 'tenant_id', 'recording_id', 'created_at'),
)

recording_redaction_jobs = doc_table(
    "recording_redaction_jobs",
    Column("completed_at", When),
    Column("created_at", When),
    Column("created_by", Str),
    Column("intervals", Json),
    Column("recording_id", Str),
    Column("result_id", Str),
    Column("review_id", Str),
    Column("source", Str),
    Column("source_run_id", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ix_recording_redaction_jobs_tenant_id_state_created_at", 'tenant_id', 'state', 'created_at'),
)

speech_transcript_segments = doc_table(
    "speech_transcript_segments",
    Column("call_id", Str),
    Column("created_at", When),
    Column("end_seconds", Float),
    Column("sequence", Int),
    Column("start_seconds", Float),
    Column("transcript_id", Str),
    Index("ux_speech_transcript_segments_tenant_id_transcript_id_sequence", 'tenant_id', 'transcript_id', 'sequence', unique=True),
)

voice_recordings = doc_table(
    "voice_recordings",
    Column("call_id", Str),
    Column("created_at", When),
    Column("external_recording_id", Str),
    Column("file_name", Str),
    Column("state", Str),
    Column("transcript_id", Str),
    Column("updated_at", When),
    Index("ix_voice_recordings_tenant_id_call_id", 'tenant_id', 'call_id'),
)
