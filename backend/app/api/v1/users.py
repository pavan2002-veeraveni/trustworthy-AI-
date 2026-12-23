"""Admin-only user and RBAC role management endpoints."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, or_, select

from app.api.deps import Db, Paging, require_roles
from app.core.errors import AppError, Conflict, NotFound
from app.core.security import ROLE_PERMISSIONS, hash_password
from app.database.models import GenerationRun, User
from app.schemas.api import CreateUserRequest, UpdateRoleRequest, UpdateStatusRequest, envelope
from app.services.users import count_active_admins, serialize_user

router = APIRouter(prefix="/users", tags=["users"])
AdminOnly = Depends(require_roles("admin"))


@router.get("/rbac", dependencies=[AdminOnly])
def rbac_matrix():
    """Return all roles and their assigned permissions."""
    return envelope({role: list(perms) for role, perms in ROLE_PERMISSIONS.items()})


@router.get("", dependencies=[AdminOnly])
def list_users(db: Db, paging: Paging, role: str = ""):
    query = select(User)
    if paging.q:
        query = query.where(or_(User.username.icontains(paging.q, autoescape=True),
                                User.email.icontains(paging.q, autoescape=True),
                                User.full_name.icontains(paging.q, autoescape=True)))
    if role:
        query = query.where(User.role == role)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(User.created_at.desc()).offset(paging.offset).limit(paging.size))
    return envelope([serialize_user(u) for u in rows], **paging.meta(total))


@router.post("", status_code=201, dependencies=[AdminOnly])
def create_user(body: CreateUserRequest, db: Db):
    username = body.username.strip()
    email = body.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise Conflict("Please provide a valid email address")
    if db.scalar(select(User).where(func.lower(User.username) == username.lower())):
        raise Conflict("Username is already taken")
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise Conflict("Email is already registered")
    user = User(
        username=username,
        email=email,
        full_name=body.full_name.strip() or username,
        role=body.role,
        password_hash=hash_password(body.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return envelope(serialize_user(user))


@router.post("/{user_id}/role")
def update_role(user_id: str, body: UpdateRoleRequest, db: Db,
                admin: User = Depends(require_roles("admin"))):
    user = db.get(User, user_id)
    if not user:
        raise NotFound("User not found")
    if user.id == admin.id and body.role != "admin":
        raise AppError("Administrators cannot demote themselves")
    if user.role == "admin" and body.role != "admin" and count_active_admins(db) <= 1:
        raise AppError("Cannot demote the last active administrator")
    user.role = body.role
    db.commit()
    db.refresh(user)
    return envelope(serialize_user(user))


@router.post("/{user_id}/status")
def update_status(user_id: str, body: UpdateStatusRequest, db: Db,
                  admin: User = Depends(require_roles("admin"))):
    user = db.get(User, user_id)
    if not user:
        raise NotFound("User not found")
    if user.id == admin.id and not body.is_active:
        raise AppError("Administrators cannot deactivate themselves")
    if user.role == "admin" and not body.is_active and count_active_admins(db) <= 1:
        raise AppError("Cannot deactivate the last active administrator")
    user.is_active = body.is_active
    db.commit()
    db.refresh(user)
    return envelope(serialize_user(user))


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: str, db: Db, admin: User = Depends(require_roles("admin"))):
    user = db.get(User, user_id)
    if not user:
        raise NotFound("User not found")
    if user.id == admin.id:
        raise AppError("Administrators cannot delete themselves")
    if user.role == "admin" and count_active_admins(db) <= 1:
        raise AppError("Cannot delete the last active administrator")
    runs_count = db.scalar(select(func.count()).select_from(GenerationRun)
                           .where(GenerationRun.user_id == user.id)) or 0
    if runs_count > 0:
        raise Conflict("User has existing generation runs. Deactivate the account instead.")
    db.delete(user)
    db.commit()
    return Response(status_code=204)
