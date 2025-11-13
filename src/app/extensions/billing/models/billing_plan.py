import uuid as uuid_pkg
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import DateTime, Float, Integer, String, Boolean, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ....core.db.database import Base
from ..enums import BillingType, UsageUnit


class BillingPlan(Base):
    """
    Plan de billing que define precios y límites.

    Puede ser:
    - Suscripción (monthly_price > 0, is_recurring=True)
    - Usage-based (price_per_unit > 0, billing_type=USAGE_BASED)
    """
    __tablename__ = "billing_plan"

    id: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default_factory=uuid7,
        init=False
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True, default=None)

    billing_type: Mapped[BillingType] = mapped_column(
        SQLEnum(BillingType, name="billing_type", create_type=True),
        nullable=False
    )

    # Para suscripciones
    monthly_price: Mapped[float] = mapped_column(Float, default=0.0)
    annual_price: Mapped[float] = mapped_column(Float, default=0.0)
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)

    # Para usage-based
    unit_type: Mapped[UsageUnit | None] = mapped_column(
        SQLEnum(UsageUnit, name="usage_unit", create_type=True),
        nullable=True,
        default=None
    )
    price_per_unit: Mapped[float] = mapped_column(Float, default=0.0)

    # Límites
    max_usage_limit: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)

    # Metadata
    features: Mapped[dict] = mapped_column(JSONB, default_factory=dict)
    metadata: Mapped[dict] = mapped_column(JSONB, default_factory=dict)

    # Estado
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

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
