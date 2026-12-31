"""Public access requests and one-time password-setting tokens."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from modelbench.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from modelbench.database.models.auth import User


class AccessRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A public account request awaiting admin review."""

    __tablename__ = "access_requests"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), index=True, nullable=False)
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    role_requested: Mapped[str] = mapped_column(String(32), nullable=False)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True, nullable=False)
    admin_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reviewed_by_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provisioned_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    provisioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    reviewed_by: Mapped[User | None] = relationship(
        "User",
        foreign_keys=[reviewed_by_id],
    )
    provisioned_user: Mapped[User | None] = relationship(
        "User",
        foreign_keys=[provisioned_user_id],
    )

    @property
    def is_provisioned(self) -> bool:
        return bool(self.provisioned_user_id and self.provisioned_at)


class PasswordResetToken(UUIDPrimaryKeyMixin, Base):
    """A single-use, expiring password-setting link; only the token digest is stored."""

    __tablename__ = "password_reset_tokens"

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
