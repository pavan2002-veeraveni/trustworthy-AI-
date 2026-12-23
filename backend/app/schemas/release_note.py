from typing import Literal

from pydantic import BaseModel, Field

Audience = Literal["developer", "end-user", "admin"]


class ReleaseNote(BaseModel):
    title: str = Field(max_length=80)
    audience: Audience
    summary: str = Field(min_length=40, max_length=400)
    changes: list[str] = Field(min_length=2, max_length=8)
    breaking: bool = Field(strict=True)
    citations: list[str]
