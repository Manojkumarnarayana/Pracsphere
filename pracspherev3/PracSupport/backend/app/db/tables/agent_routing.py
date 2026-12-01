"""Tables of `agent_routing` (REVIEWED 2026-10-30, phase 4).

Omnichannel agent routing: agent profiles and presence, routing rules, assignments, transfers, participants, queue SLA snapshots and supervisor sessions (all tenant tables)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


agent_presence = doc_table(
    "agent_presence",
    Column("created_at", When),
    Column("heartbeat_at", When),
    Column("state", Str),
    Column("updated_at", When),
    Column("user_id", Str),
    Index("ux_agent_presence_tenant_id_user_id", 'tenant_id', 'user_id', unique=True),
)

agent_profiles = doc_table(
    "agent_profiles",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("display_name", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Column("user_id", Str),
    Index("ux_agent_profiles_tenant_id_user_id", 'tenant_id', 'user_id', unique=True),
)

conversation_transfers = doc_table(
    "conversation_transfers",
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("from_user_id", Str),
    Column("to_queue_key", Str),
    Column("to_user_id", Str),
)

omnichannel_participants = doc_table(
    "omnichannel_participants",
    Column("active", Bool),
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("participant_id", Str),
    Column("participant_type", Str),
    Column("role", Str),
    Column("updated_at", When),
    Index("ux_omnichannel_participants_tenant_id_conversation_id__4b3ab9a3", 'tenant_id', 'conversation_id', 'participant_type', 'participant_id', unique=True),
)

queue_sla_snapshots = doc_table(
    "queue_sla_snapshots",
    Column("captured_at", When),
    Column("created_at", When),
    Column("queue_key", Str),
    Index("ix_queue_sla_snapshots_tenant_id_queue_key_captured_at", 'tenant_id', 'queue_key', 'captured_at'),
)

routing_assignments = doc_table(
    "routing_assignments",
    Column("agent_user_id", Str),
    Column("assigned_at", When),
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("queue_key", Str),
    Column("rule_key", Str),
    Column("state", Str),
    Column("transferred_at", When),
    Column("updated_at", When),
    Index("ix_routing_assignments_tenant_id_conversation_id_state", 'tenant_id', 'conversation_id', 'state'),
    Index("ix_routing_assignments_tenant_id_agent_user_id_state", 'tenant_id', 'agent_user_id', 'state'),
)

routing_rules = doc_table(
    "routing_rules",
    Column("active", Bool),
    Column("channels", Json),
    Column("created_at", When),
    Column("created_by", Str),
    Column("key", Str),
    Column("priority", Int),
    Column("queue_key", Str),
    Column("required_skills", Json),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_routing_rules_tenant_id_key", 'tenant_id', 'key', unique=True),
)

supervisor_sessions = doc_table(
    "supervisor_sessions",
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("started_at", When),
    Column("state", Str),
    Column("supervisor_user_id", Str),
    Column("updated_at", When),
)
