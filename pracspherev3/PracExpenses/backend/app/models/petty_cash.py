"""Petty cash tables (one-cashbook model, studied 2026-11-16 with test data). Every row carries the firm (PracAuth tenant).

* CashBook   - a petty cash book (one-cashbook "cashbook"): who keeps the cash (custodian), the imprest it is topped up to, and what
               it tracks (`kind`): `cash` = a physical cash box (its balance is "Cash in hand"), `float` = a spending float a staff
               member holds and spends by cash, UPI or card (its balance is "Staff float balance"). Empty: not yet reviewed (books
               made before 20-11-2026); an admin sets it.
* CashParty  - who the cash went to or came from (customer, supplier, employee, creditor, debtor, owner, other). No address
               here (RULE 7): a party linked to PracHub reads its structured address there.
* CashHead   - one-cashbook "category": income and expense (profit and loss), receipt and payment (capital, transfers). An
               expense head can point at an expense category, so petty cash and claims add up under one category and ledger.
* CashEntry  - one cash in or cash out. A reimbursement paid in cash from a book is an entry linked to the expense.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Index, Numeric, String, Text, Time, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import Timestamps, UTCDateTime, UUIDPk

MONEY = Numeric(14, 2)
PARTY_KINDS = ("customer", "supplier", "employee", "creditor", "debtor", "owner", "other")
HEAD_KINDS = ("income", "expense", "receipt", "payment")  # income / receipt are cash in; expense / payment are cash out
MODES = ("cash", "upi", "card", "net_banking", "cheque", "other")
DIRECTIONS = ("in", "out")
BOOK_KINDS = ("cash", "float")
SOURCE_KINDS = ("reimbursement", "moved_from_expense")


class CashBook(UUIDPk, Timestamps, Base):
    __tablename__ = "cash_books"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_cash_books_tenant_name"),)

    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    custodian_employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("expense_employees.id"), nullable=True)
    imprest_amount: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)  # the float the book is topped up to
    low_balance: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)  # warn when the balance falls below this
    ledger: Mapped[str] = mapped_column(String(160), default="Petty Cash", nullable=False)  # cash ledger in the books
    kind: Mapped[str | None] = mapped_column(String(10), nullable=True)  # cash | float | None (not reviewed yet)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)


class CashParty(UUIDPk, Timestamps, Base):
    __tablename__ = "cash_parties"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_cash_parties_tenant_name"),)

    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    kind: Mapped[str] = mapped_column(String(12), default="other", nullable=False)
    phone: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    email: Mapped[str] = mapped_column(String(254), default="", nullable=False)
    employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("expense_employees.id"), nullable=True)
    hub_party_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # PracHub party master (addresses live there)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CashHead(UUIDPk, Timestamps, Base):
    __tablename__ = "cash_heads"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_cash_heads_tenant_name"),)

    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    ledger: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    expense_category_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("expense_categories.id"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CashEntry(UUIDPk, Timestamps, Base):
    __tablename__ = "cash_entries"
    __table_args__ = (UniqueConstraint("tenant_id", "number", name="uq_cash_entries_tenant_number"),
                      Index("ix_cash_entries_book_date", "book_id", "entry_date"))

    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    number: Mapped[str] = mapped_column(String(30), nullable=False)  # PC/2026/0001, per firm and year
    book_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cash_books.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(3), nullable=False)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    entry_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    party_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cash_parties.id"), nullable=False)
    head_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cash_heads.id"), nullable=False)
    mode: Mapped[str] = mapped_column(String(12), default="cash", nullable=False)
    remarks: Mapped[str] = mapped_column(Text, default="", nullable=False)
    bill_reference: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    receipt_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("receipt_files.id"), nullable=True)
    # Included GST, as on expenses (Sai, 17-11-2026): the amount includes it; tax_amount = amount x rate / (100 + rate)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"), server_default="0", nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"), server_default="0", nullable=False)
    # The reimbursement of this expense, paid from this book. Unique: a repeated Pay can never write a second cash out.
    expense_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("expenses.id"), nullable=True, index=True, unique=True)
    # Where the entry came from when it was not typed here (20-11-2026): a reimbursement, or an expense moved from My Expenses.
    # The expense number stays even when the expense itself is gone (moved), so its audit history can be opened.
    source_kind: Mapped[str] = mapped_column(String(24), default="", server_default="", nullable=False)
    source_ref: Mapped[str] = mapped_column(String(30), default="", server_default="", nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)  # deleted entries stay for the audit trail
    deleted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    delete_reason: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    # Approval (Sai, 18-11-2026): what a member records waits for a manager other than the recorder; managers' own entries,
    # reimbursements paid from the book and entries from before this rule are approved. Pending counts in the balance (the cash has
    # moved); refused leaves it, like deleted, and goes back to pending when the recorder corrects it.
    status: Mapped[str] = mapped_column(String(10), default="approved", server_default="approved", nullable=False)  # pending | approved | refused
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    refuse_reason: Mapped[str] = mapped_column(String(300), default="", server_default="", nullable=False)
