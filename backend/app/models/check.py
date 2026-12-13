from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    desc,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampUUIDMixin


class Check(TimestampUUIDMixin, Base):
    """Privacy-first record of a scam check (no raw user text stored by default)."""

    __tablename__ = "checks"
    __table_args__ = (
        Index("ix_checks_user_created_desc", "user_id", desc("created_at")),
        Index(
            "ix_checks_expires_at",
            "expires_at",
            postgresql_where=text("expires_at IS NOT NULL"),
        ),
        Index(
            "uq_checks_user_idempotency_key",
            "user_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    input_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    verdict: Mapped[str | None] = mapped_column(String(32), nullable=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    text_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    input_length: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    opted_in_contribution: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Rendered non-PII explanation fields persisted for GET /checks/{id}
    headline: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_steps: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    checks_performed: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    checks_not_performed: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    processing_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    user = relationship("User", back_populates="checks")
    findings = relationship(
        "FindingRecord",
        back_populates="check",
        cascade="all, delete-orphan",
        order_by="FindingRecord.created_at",
    )
    indicators = relationship(
        "IndicatorRecord",
        back_populates="check",
        cascade="all, delete-orphan",
    )

    @property
    def summary_metadata(self) -> dict[str, Any]:
        return {"input_type": self.input_type, "verdict": self.verdict}
