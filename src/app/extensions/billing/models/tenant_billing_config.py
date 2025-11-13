import uuid as uuid_pkg
from datetime import UTC, datetime

from sqlalchemy import DateTime, String, ForeignKey, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ....core.db.database import Base
from ..enums import BillingType


class TenantBillingConfig(Base):
    """
    Configuración de billing de un tenant (usuario).

    Define qué tipo de billing usa y configuración del proveedor de pago.
    """
    __tablename__ = "tenant_billing_config"

    id: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default_factory=uuid7,
        init=False
    )

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True
    )

    billing_type: Mapped[BillingType] = mapped_column(
        SQLEnum(BillingType, name="billing_type", create_type=False),
        nullable=False,
        default=BillingType.USAGE_BASED
    )

    # Proveedor de pago activo
    active_provider: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        default=None
    )

    # Configuración de proveedores (API keys, customer IDs, etc)
    provider_config: Mapped[dict] = mapped_column(JSONB, default_factory=dict)

    # Moneda
    currency: Mapped[str] = mapped_column(String(3), default="USD")

    # Metadata
    metadata: Mapped[dict] = mapped_column(JSONB, default_factory=dict)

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
