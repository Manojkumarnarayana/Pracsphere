import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse

from app.core.database import SessionLocal
from app.models.tenant import Tenant
from app.models.tenant_membership import TenantMembership
from app.models.user import User


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--user-email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--slug", required=True)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == args.user_email.lower()).first()
        if not user:
            raise SystemExit("User not found")

        existing = db.query(Tenant).filter(Tenant.slug == args.slug.lower()).first()
        if existing:
            raise SystemExit("Tenant slug already exists")

        tenant = Tenant(
            name=args.name,
            slug=args.slug.lower(),
            is_active=True,
        )
        db.add(tenant)
        db.flush()

        membership = TenantMembership(
            tenant_id=tenant.id,
            user_id=user.id,
            role="owner",
            is_active=True,
        )
        db.add(membership)
        db.commit()

        print(f"Created tenant: {tenant.name} ({tenant.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()
