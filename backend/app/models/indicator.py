from uuid import UUID

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampUUIDMixin


class IndicatorRecord(TimestampUUIDMixin, Base):
    """Hashed + masked entity indicator extracted from a check."""

    __tablename__ = "indicators"
    __table_args__ = (
        UniqueConstraint("check_id", "type", "value_hash", name="uq_indicators_check_type_hash"),
    )

    check_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("checks.id", ondelete="CASCADE"),
        nullable=False,
    )
    type: Mapped[str] = mapped_column(String(24), nullable=False)
    value_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    value_masked: Mapped[str] = mapped_column(String(255), nullable=False)

    check = relationship("Check", back_populates="indicators")
