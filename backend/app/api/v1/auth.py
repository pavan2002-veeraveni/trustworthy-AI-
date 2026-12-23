"""Authentication endpoints: register (end-user), login, me, logout."""
from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import Config, CurrentUser, Db, Limited
from app.core.errors import Conflict, Unauthorized
from app.core.security import create_access_token, hash_password, verify_password
from app.database.models import User
from app.schemas.api import LoginRequest, RegisterRequest, envelope
from app.services.users import find_by_login, serialize_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_session(user: User, settings) -> dict:
    token = create_access_token(
        user_id=user.id,
        username=user.username,
        role=user.role,
        secret=settings.jwt_secret_key.get_secret_value(),
        expire_minutes=settings.access_token_expire_minutes,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
        "user": serialize_user(user, include_permissions=True),
    }


@router.post("/register", status_code=201, dependencies=[Limited])
def register(body: RegisterRequest, db: Db, settings: Config):
    """Self-registration always assigns the least-privileged 'end-user' role."""
    username = body.username.strip()
    email = body.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise Conflict("Please provide a valid email address")
    if db.scalar(select(User).where(func.lower(User.username) == username.lower())):
        raise Conflict(
            f"Username '{username}' is already taken. Please pick a unique username "
            "(multiple users can share the 'end-user' role)."
        )
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise Conflict("Email is already registered")
    user = User(
        username=username,
        email=email,
        full_name=body.full_name.strip() or username,
        role="end-user",
        password_hash=hash_password(body.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return envelope(_issue_session(user, settings))


@router.post("/login", dependencies=[Limited])
def login(body: LoginRequest, db: Db, settings: Config):
    user = find_by_login(db, body.username)
    if user is None or not verify_password(body.password, user.password_hash):
        raise Unauthorized("Invalid username/email or password")
    if not user.is_active:
        raise Unauthorized("This account has been deactivated by an administrator")
    return envelope(_issue_session(user, settings))


@router.get("/demo-accounts")
def demo_accounts(settings: Config):
    """Return env-configured demo credentials only when explicitly enabled."""
    if not (settings.seed_demo_users and settings.expose_demo_credentials):
        return envelope([])
    specs = (
        ("admin", "Admin", "admin",
         "Full access, user & RBAC management, delete docs, claim review",
         settings.demo_admin_password),
        ("developer", "Developer", "developer",
         "Upload/seed docs, generate, validate, run evaluations, view traces",
         settings.demo_developer_password),
        ("enduser", "End User", "end-user",
         "Browse docs, search, generate & view end-user release notes",
         settings.demo_enduser_password),
    )
    items = [
        {"username": u, "label": label, "role": role, "desc": desc,
         "password": secret.get_secret_value().strip()}
        for u, label, role, desc, secret in specs
        if secret and secret.get_secret_value().strip()
    ]
    return envelope(items)


@router.get("/me")
def me(user: CurrentUser):
    return envelope(serialize_user(user, include_permissions=True))


@router.post("/logout")
def logout(user: CurrentUser):
    return envelope({"logged_out": True, "username": user.username})
