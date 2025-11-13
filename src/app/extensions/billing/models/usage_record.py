import uuid as uuid_pkg
from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, Integer, ForeignKey, Boolean, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ....core.db.database import Base
from ..enums import UsageUnit


class UsageRecord(Base):
    """
    Registro de uso de recursos.

    Cada vez que un usuario consume un recurso (crea encuesta, genera contenido, etc),
    se crea un registro aquí con el costo asociado.
    """
    __tablename__ = "usage_record"

    id: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default_factory=uuid7,
        init=False
    )

    # Tenant y usuario
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Tipo y cantidad de uso
    unit_type: Mapped[UsageUnit] = mapped_column(
        SQLEnum(UsageUnit, name="usage_unit", create_type=False),
        nullable=False,
        index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1)

    # Pricing
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)

    # Recurso relacionado (opcional)
    resource_id: Mapped[uuid_pkg.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        default=None
    )

    # Metadata adicional
    metadata: Mapped[dict] = mapped_column(JSONB, default_factory=dict)

    # Estado de cobro
    is_charged: Mapped[bool] = mapped_column(Boolean, default=False)
    charged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default_factory=lambda: datetime.now(UTC),
        index=True
    )
