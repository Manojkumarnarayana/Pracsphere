"""Tables of `agent_assist` (REVIEWED 2026-10-30, phase 4).

Omnichannel conversations and messages, agent-assist requests, results and feedback, conversation classifications (all tenant tables)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


agent_assist_feedback = doc_table(
    "agent_assist_feedback",
    Column("created_at", When),
    Column("created_by", Str),
    Column("result_id", Str),
    Index("ix_agent_assist_feedback_tenant_id_result_id_created_at", 'tenant_id', 'result_id', 'created_at'),
)

agent_assist_requests = doc_table(
    "agent_assist_requests",
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("requested_by", Str),
    Index("ix_agent_assist_requests_tenant_id_conversation_id_created_at", 'tenant_id', 'conversation_id', 'created_at'),
)

agent_assist_results = doc_table(
    "agent_assist_results",
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("engine", Str),
    Column("request_id", Str),
    Column("summary", Str),
    Column("updated_at", When),
    Index("ix_agent_assist_results_tenant_id_conversation_id_created_at", 'tenant_id', 'conversation_id', 'created_at'),
)

conversation_classifications = doc_table(
    "conversation_classifications",
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ux_conversation_classifications_tenant_id_conversation_id", 'tenant_id', 'conversation_id', unique=True),
)

omnichannel_conversations = doc_table(
    "omnichannel_conversations",
    Column("assigned_agent_user_id", Str),
    Column("assignment_state", Str),
    Column("channel", Str),
    Column("contact_id", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_organization_id", Str),
    Column("last_message_at", When),
    Column("queue_key", Str),
    Column("related_type", Str),
    Column("state", Str),
    Column("subject", Str),
    Column("updated_at", When),
    Index("ix_omnichannel_conversations_tenant_id_last_message_at", 'tenant_id', 'last_message_at'),
)

omnichannel_messages = doc_table(
    "omnichannel_messages",
    Column("actor_id", Str),
    Column("actor_type", Str),
    Column("channel", Str),
    Column("content_type", Str),
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("message", Str),
    Column("message_id", Str),
    Column("updated_at", When),
    Column("visible_to_customer", Bool),
    Index("ix_omnichannel_messages_tenant_id_conversation_id_created_at", 'tenant_id', 'conversation_id', 'created_at'),
)
