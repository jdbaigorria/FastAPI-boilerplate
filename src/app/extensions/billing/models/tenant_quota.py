import uuid as uuid_pkg
from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ....core.db.database import Base


class TenantQuota(Base):
    """
    Quota/créditos de un tenant (usuario).

    Para usage-based: almacena los créditos prepagados
    Para subscription: almacena el uso actual vs límite
    """
    __tablename__ = "tenant_quota"

    id: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default_factory=uuid7,
        init=False
    )

    # En este boilerplate, tenant_id es equivalente a user_id
    # En una app multi-tenant real, sería el ID de la organización
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Para usage-based billing
    prepaid_credits: Mapped[float] = mapped_column(Float, default=0.0)

    # Para tracking de uso
    current_usage: Mapped[int] = mapped_column(Integer, default=0)
    usage_limit: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)

    # Control de reset
    last_reset: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default_factory=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=None,
        onupdate=lambda: datetime.now(UTC)
    )
