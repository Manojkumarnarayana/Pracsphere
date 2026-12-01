"""Tables of `close_control` (REVIEWED 2026-10-30, phase 4).

Month-end close periods, tasks, locks, events and the bank / balance-sheet reconciliation items (`period_end` is a column: the dashboard counts by it)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


balance_sheet_reconciliation_items = doc_table(
    "balance_sheet_reconciliation_items",
    Column("account_key", Str),
    Column("state", Str),
    Column("period_end", When),
    Index("ix_balance_sheet_reconciliation_items_tenant_id_accoun_4723ad75", 'tenant_id', 'account_key', 'period_end'),
)

bank_reconciliation_items = doc_table(
    "bank_reconciliation_items",
    Column("account_key", Str),
    Column("state", Str),
    Column("period_end", When),
    Index("ix_bank_reconciliation_items_tenant_id_account_key_period_end", 'tenant_id', 'account_key', 'period_end'),
)

close_control_events = doc_table(
    "close_control_events",
    Column("actor_id", Str),
    Column("created_at", When),
    Column("event_type", Str),
    Column("period_id", Str),
    Index("ix_close_control_events_tenant_id_period_id_created_at", 'tenant_id', 'period_id', 'created_at'),
)

close_period_locks = doc_table(
    "close_period_locks",
    Column("created_at", When),
    Column("locked_at", When),
    Column("locked_by", Str),
    Column("period_id", Str),
    Column("state", Str),
    Column("unlocked_at", When),
    Column("unlocked_by", Str),
    Column("updated_at", When),
    Index("ix_close_period_locks_tenant_id_period_id_state", 'tenant_id', 'period_id', 'state'),
)

month_end_close_periods = doc_table(
    "month_end_close_periods",
    Column("calendar_key", Str),
    Column("closed_at", When),
    Column("closed_by", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("locked", Bool),
    Column("locked_at", When),
    Column("period_key", Str),
    Column("state", Str),
    Column("unlocked_at", When),
    Column("updated_at", When),
    Column("period_start", When),
    Column("period_end", When),
    Index("ux_month_end_close_periods_tenant_id_period_key", 'tenant_id', 'period_key', unique=True),
)

month_end_close_tasks = doc_table(
    "month_end_close_tasks",
    Column("completed_at", When),
    Column("completed_by", Str),
    Column("created_at", When),
    Column("owner_role", Str),
    Column("period_id", Str),
    Column("sequence", Int),
    Column("state", Str),
    Column("task_key", Str),
    Column("title", Str),
    Column("updated_at", When),
    Index("ux_month_end_close_tasks_tenant_id_period_id_sequence", 'tenant_id', 'period_id', 'sequence', unique=True),
)
