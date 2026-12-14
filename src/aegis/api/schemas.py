"""Request and response models for the agent API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class QueryIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    project_id: str = Field(pattern=r"^[a-z][a-z0-9-]{2,40}$")
    user_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{1,63}$")
    region: str = Field(default="us-central1", pattern=r"^[a-z0-9-]{2,40}$")


class QueryOut(BaseModel):
    request_id: str
    decision: str
    answer: str
    simulated: bool
    model: str
    refusal_id: str | None = None
    refusal_reason: str | None = None
    redactions: list[dict[str, Any]]
    redacted_message: str
    citations: list[dict[str, Any]]
    trace: list[dict[str, Any]]
    prompt_tokens: int
    output_tokens: int
    flags: list[str]
