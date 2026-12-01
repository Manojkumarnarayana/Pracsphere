"""Tables of `audio_stream_bridge` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


audio_stream_chunks = doc_table(
    "audio_stream_chunks",
    Column("byte_count", Int),
    Column("created_at", When),
    Column("sequence", Int),
    Column("stream_id", Str),
    Index("ux_audio_stream_chunks_tenant_id_stream_id_sequence", 'tenant_id', 'stream_id', 'sequence', unique=True),
)

audio_stream_sessions = doc_table(
    "audio_stream_sessions",
    Column("byte_count", Int),
    Column("call_id", Str),
    Column("chunk_count", Int),
    Column("closed_at", When),
    Column("created_at", When),
    Column("session_id", Str),
    Column("state", Str),
    Column("updated_at", When),
    Column("user_id", Str),
    Index("ix_audio_stream_sessions_tenant_id_session_id_created_at", 'tenant_id', 'session_id', 'created_at'),
)

audio_stream_transcripts = doc_table(
    "audio_stream_transcripts",
    Column("created_at", When),
    Column("end_seconds", Float),
    Column("final", Bool),
    Column("sequence", Int),
    Column("start_seconds", Float),
    Column("stream_id", Str),
    Index("ix_audio_stream_transcripts_tenant_id_stream_id_sequence", 'tenant_id', 'stream_id', 'sequence'),
)
