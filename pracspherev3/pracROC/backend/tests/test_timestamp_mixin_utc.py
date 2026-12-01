from app.models.auth_session import AuthSession
from app.models.base import TimestampMixin, utc_now
from app.models.company_master_history import CompanyMasterHistory
from app.models.password_reset import PasswordResetToken


def _default(column):
    return column.default.arg


def test_timestamp_mixin_writes_aware_utc():
    table = CompanyMasterHistory.__table__  # any TimestampMixin model
    assert issubclass(CompanyMasterHistory, TimestampMixin)
    created = _default(table.c.created_at)
    updated = table.c.updated_at
    # SQLAlchemy wraps the callable, so compare by name.
    assert {created.__name__, _default(updated).__name__, updated.onupdate.arg.__name__} == {"utc_now"}
    assert utc_now().utcoffset().total_seconds() == 0


def test_models_with_their_own_timestamp_defaults_use_aware_utc():
    for column in (AuthSession.__table__.c.created_at, CompanyMasterHistory.__table__.c.event_at, PasswordResetToken.__table__.c.created_at):
        assert column.default.arg.__name__ == "utc_now", column
