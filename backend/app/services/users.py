"""User management helpers and env-configured demo account seeding (no hardcoded passwords)."""
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password, permissions_for
from app.database.models import User

log = logging.getLogger("app.users")


def serialize_user(user: User, *, include_permissions: bool = False) -> dict:
    data = {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
    }
    if include_permissions:
        data["permissions"] = permissions_for(user.role)
    return data


def find_by_login(db: Session, identifier: str) -> User | None:
    clean = identifier.strip().lower()
    return db.scalar(
        select(User).where((func.lower(User.username) == clean) | (func.lower(User.email) == clean))
    )


def count_active_admins(db: Session) -> int:
    return db.scalar(
        select(func.count()).select_from(User).where(User.role == "admin", User.is_active.is_(True))
    ) or 0


def seed_demo_users(db: Session, settings: Settings) -> int:
    """Seed role accounts only from environment variables (never hardcoded credentials)."""
    specs = (
        ("admin", "admin@example.local", "Platform Admin", "admin", settings.demo_admin_password),
        ("developer", "developer@example.local", "Lead Developer", "developer", settings.demo_developer_password),
        ("enduser", "enduser@example.local", "Product End User", "end-user", settings.demo_enduser_password),
    )
    created = 0
    for username, email, full_name, role, secret in specs:
        password = secret.get_secret_value().strip() if secret else ""
        if not password:
            continue
        existing = db.scalar(select(User).where(User.username == username))
        if existing is None:
            db.add(User(
                username=username,
                email=email,
                full_name=full_name,
                role=role,
                password_hash=hash_password(password),
                is_active=True,
            ))
            created += 1
    if created:
        db.commit()
        log.info("seeded %s RBAC accounts from environment configuration", created)
    return created
