"""Request schemas. Responses use the envelope {"data": ..., "meta": ...}."""
from typing import Literal

from pydantic import BaseModel, Field

from .release_note import Audience


Role = Literal["admin", "developer", "end-user"]


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: str = Field(min_length=5, max_length=120)
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=6, max_length=128)


class CreateUserRequest(RegisterRequest):
    role: Role = "end-user"


class UpdateRoleRequest(BaseModel):
    role: Role


class UpdateStatusRequest(BaseModel):
    is_active: bool


class GenerateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=80)
    audience: Audience = "developer"
    prompt: str = Field(min_length=5, max_length=2000)
    context: str = Field(default="", max_length=4000)
    top_k: int | None = Field(default=None, ge=1, le=10)


class ValidateRequest(BaseModel):
    raw_output: str = Field(min_length=1, max_length=20_000)


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=4, ge=1, le=10)


class EvaluationRequest(BaseModel):
    name: str = Field(default="Held-out evaluation", max_length=120)
    sample_size: int = Field(default=30, ge=1, le=30)


class LabelRequest(BaseModel):
    label: Literal["SUPPORTED", "UNSUPPORTED", "CONTRADICTED"]
    reason: str = Field(default="", max_length=500)


def envelope(data: object, **meta: object) -> dict:
    return {"data": data, "meta": meta or None}
