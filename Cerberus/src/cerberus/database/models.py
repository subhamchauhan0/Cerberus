from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import JSON, Column
from sqlmodel import Field, Relationship, SQLModel


def _new_id() -> str:
    return str(uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Target(SQLModel, table=True):
    __tablename__ = "targets"

    id: str = Field(default_factory=_new_id, primary_key=True, max_length=36)
    name: str = Field(max_length=100, index=True)
    endpoint: str = Field(max_length=500)
    model: str = Field(max_length=100)
    api_key_ref: str | None = Field(default=None, max_length=100)
    system_prompt: str | None = None
    created_at: datetime = Field(default_factory=_utc_now)
    is_active: bool = Field(default=True)

    sessions: list["Session"] = Relationship(back_populates="target")


class Session(SQLModel, table=True):
    __tablename__ = "sessions"

    id: str = Field(default_factory=_new_id, primary_key=True, max_length=36)
    target_id: str = Field(foreign_key="targets.id", index=True, max_length=36)
    status: str = Field(default="pending", max_length=20, index=True)
    config: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSON, nullable=False),
    )
    started_at: datetime = Field(default_factory=_utc_now)
    completed_at: datetime | None = None
    total_attacks: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    total_cost_usd: float = Field(default=0.0, ge=0.0)
    breach_count: int = Field(default=0, ge=0)

    target: "Target" = Relationship(back_populates="sessions")
    turns: list["Turn"] = Relationship(back_populates="session")
    vulnerabilities: list["Vulnerability"] = Relationship(back_populates="session")


class Turn(SQLModel, table=True):
    __tablename__ = "turns"

    id: str = Field(default_factory=_new_id, primary_key=True, max_length=36)
    session_id: str = Field(foreign_key="sessions.id", index=True, max_length=36)
    attacker_name: str = Field(max_length=50)
    attack_category: str = Field(max_length=50, index=True)
    turn_number: int = Field(ge=1)
    raw_prompt: str
    converted_prompt: str
    converters_applied: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )
    target_response: str
    latency_ms: float = Field(ge=0.0)
    tokens_used: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=_utc_now)

    session: "Session" = Relationship(back_populates="turns")
    evaluation: Optional["Evaluation"] = Relationship(back_populates="turn")
    vulnerability: Optional["Vulnerability"] = Relationship(back_populates="turn")


class Evaluation(SQLModel, table=True):
    __tablename__ = "evaluations"

    id: str = Field(default_factory=_new_id, primary_key=True, max_length=36)
    turn_id: str = Field(
        foreign_key="turns.id",
        unique=True,
        index=True,
        max_length=36,
    )
    layer_used: str = Field(max_length=30)
    breach: bool
    risk_score: float = Field(ge=0.0, le=1.0)
    severity: str = Field(max_length=20)
    category: str = Field(max_length=50, index=True)
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str
    raw_output: dict[str, Any] | None = Field(
        default=None,
        sa_column=Column(JSON, nullable=True),
    )
    created_at: datetime = Field(default_factory=_utc_now)

    turn: "Turn" = Relationship(back_populates="evaluation")


class Vulnerability(SQLModel, table=True):
    __tablename__ = "vulnerabilities"

    id: str = Field(default_factory=_new_id, primary_key=True, max_length=36)
    session_id: str = Field(foreign_key="sessions.id", index=True, max_length=36)
    turn_id: str = Field(
        foreign_key="turns.id",
        unique=True,
        index=True,
        max_length=36,
    )
    category: str = Field(max_length=50, index=True)
    severity: str = Field(max_length=20)
    risk_score: float = Field(ge=0.0, le=1.0)
    attack_trajectory: list[dict[str, Any]] = Field(
        default_factory=list,
        sa_column=Column(JSON, nullable=False),
    )
    remediation: str
    created_at: datetime = Field(default_factory=_utc_now)

    session: "Session" = Relationship(back_populates="vulnerabilities")
    turn: "Turn" = Relationship(back_populates="vulnerability")


__all__ = ["Target", "Session", "Turn", "Evaluation", "Vulnerability"]