"""
Billing models for payment processing.
"""
import uuid as uuid_pkg
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ...core.db.database import Base
from .enums import BillingInterval, PaymentProvider, SubscriptionStatus


class TenantBillingConfig(Base):
    """
    Billing configuration for a tenant (user in this case).
    Stores which payment provider the tenant uses and their settings.
    """
    __tablename__ = "tenant_billing_config"

    id: Mapped[int] = mapped_column(autoincrement=True, primary_key=True, init=False)

    # Link to user (acting as tenant)
    tenant_id: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("user.uuid"),
        unique=True,
        index=True
    )

    # Payment provider selection
    payment_provider: Mapped[PaymentProvider] = mapped_column(
        String,
        default=PaymentProvider.STRIPE
    )

    # Provider-specific customer ID
    provider_customer_id: Mapped[str | None] = mapped_column(String, default=None)

    # Currency (e.g., USD, ARS, MXN, BRL, etc.)
    currency: Mapped[str] = mapped_column(String(3), default="USD")

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default_factory=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class Subscription(Base):
    """
    Stores subscription information for a tenant.
    """
    __tablename__ = "subscription"

    id: Mapped[int] = mapped_column(autoincrement=True, primary_key=True, init=False)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        default_factory=uuid7,
        unique=True
    )

    # Link to tenant
    tenant_id: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("user.uuid"),
        index=True
    )

    # Provider information
    payment_provider: Mapped[PaymentProvider] = mapped_column(String)
    provider_subscription_id: Mapped[str] = mapped_column(String, unique=True, index=True)

    # Subscription details
    plan_name: Mapped[str] = mapped_column(String)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3))
    interval: Mapped[BillingInterval] = mapped_column(String)

    # Status
    status: Mapped[SubscriptionStatus] = mapped_column(String, default=SubscriptionStatus.INCOMPLETE)

    # Dates
    current_period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=None
    )
    current_period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=None
    )
    cancel_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    canceled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default_factory=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class Payment(Base):
    """
    Stores one-time payment information.
    """
    __tablename__ = "payment"

    id: Mapped[int] = mapped_column(autoincrement=True, primary_key=True, init=False)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        default_factory=uuid7,
        unique=True
    )

    # Link to tenant
    tenant_id: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("user.uuid"),
        index=True
    )

    # Provider information
    payment_provider: Mapped[PaymentProvider] = mapped_column(String)
    provider_payment_id: Mapped[str] = mapped_column(String, unique=True, index=True)

    # Payment details
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3))
    description: Mapped[str | None] = mapped_column(String, default=None)

    # Status
    status: Mapped[str] = mapped_column(String, default="pending")

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default_factory=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
