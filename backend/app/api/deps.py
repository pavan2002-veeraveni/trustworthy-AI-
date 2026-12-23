from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Header, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import Forbidden, Unauthorized
from app.core.rate_limit import rate_limit
from app.core.security import decode_access_token, has_permission
from app.database.models import User
from app.database.session import get_db
from app.services.llm import LLMProvider, get_provider

Db = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]
Llm = Annotated[LLMProvider, Depends(get_provider)]
Limited = Depends(rate_limit)


def get_current_user(
    db: Db,
    settings: Config,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise Unauthorized("Authentication required. Please sign in.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise Unauthorized("Authentication token missing")
    payload = decode_access_token(token, settings.jwt_secret_key.get_secret_value())
    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        raise Unauthorized("Account is inactive or no longer exists")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed_roles: str) -> Callable:
    def _checker(user: CurrentUser) -> User:
        if user.role not in allowed_roles:
            allowed = ", ".join(allowed_roles)
            raise Forbidden(f"Role '{user.role}' is not authorized. Required role: {allowed}.")
        return user

    return _checker


def require_permission(permission: str) -> Callable:
    def _checker(user: CurrentUser) -> User:
        if not has_permission(user.role, permission):
            raise Forbidden(f"Role '{user.role}' lacks permission '{permission}'.")
        return user

    return _checker


class Page:
    def __init__(self, page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
                 q: str = Query("", max_length=100)):
        self.page, self.size, self.q = page, page_size, q
        self.offset = (page - 1) * page_size

    def meta(self, total: int) -> dict:
        return {"page": self.page, "page_size": self.size, "total": total}


Paging = Annotated[Page, Depends()]
