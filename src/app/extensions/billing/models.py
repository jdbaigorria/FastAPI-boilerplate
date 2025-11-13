"""Database models for billing system."""

import uuid as uuid_pkg
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from ...core.db.database import Base
from .enums import BillingInterval, BillingType, PaymentProvider, SubscriptionStatus, UsageUnit


class Tenant(Base):
    """
    Organization/Workspace/Tenant entity.
    Multi-tenancy support for billing.
    """

    __tablename__ = "tenant"

    id: Mapped[int] = mapped_column(Integer, autoincrement=True, primary_key=True, init=False)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(UUID(as_uuid=True), default_factory=uuid7, unique=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)

    owner_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("user.id"), nullable=False, index=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default_factory=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


class BillingPlan(Base):
    """
    Billing plan definition.
    Can be subscription-based or usage-based.
    """

    __tablename__ = "billing_plan"

    id: Mapped[int] = mapped_column(Integer, autoincrement=True, primary_key=True, init=False)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(UUID(as_uuid=True), default_factory=uuid7, unique=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True, default=None)

    billing_type: Mapped[BillingType] = mapped_column(SQLEnum(BillingType), nullable=False)

    # For SUBSCRIPTION billing
    price_monthly: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    price_yearly: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)

    # For USAGE_BASED billing
    unit_type: Mapped[UsageUnit | None] = mapped_column(SQLEnum(UsageUnit), nullable=True, default=None)
    price_per_unit: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)

    # Features and limits (flexible JSON)
    # Example: {"monthly_limit": 100, "ai_moderation": true, "max_users": 5}
    features: Mapped[dict] = mapped_column(JSONB, default={})

    # Provider-specific IDs (JSON structure per provider)
    # Example: {"stripe": {"monthly": "price_xxx", "yearly": "price_yyy"}}
    provider_ids: Mapped[dict] = mapped_column(JSONB, default={})

    currencies: Mapped[list] = mapped_column(JSONB, default=["USD"])

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default_factory=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


class TenantBillingConfig(Base):
    """Billing configuration per tenant."""

    __tablename__ = "tenant_billing_config"

    id: Mapped[int] = mapped_column(Integer, autoincrement=True, primary_key=True, init=False)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(UUID(as_uuid=True), default_factory=uuid7, unique=True)

    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.id"), nullable=False, index=True, unique=True)

    billing_type: Mapped[BillingType] = mapped_column(SQLEnum(BillingType), nullable=False)
    payment_provider: Mapped[PaymentProvider] = mapped_column(
        SQLEnum(PaymentProvider), default=PaymentProvider.STRIPE
    )

    # Provider-specific configuration (customer IDs, etc.)
    # Example: {"stripe": {"customer_id": "cus_xxx"}, "mercadopago": {"payer_id": "123"}}
    provider_config: Mapped[dict] = mapped_column(JSONB, default={})

    currency: Mapped[str] = mapped_column(String(3), default="USD")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default_factory=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class TenantSubscription(Base):
    """Active subscription for a tenant (SUBSCRIPTION billing model)."""

    __tablename__ = "tenant_subscription"

    id: Mapped[int] = mapped_column(Integer, autoincrement=True, primary_key=True, init=False)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(UUID(as_uuid=True), default_factory=uuid7, unique=True)

    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.id"), nullable=False, index=True)
    plan_id: Mapped[int] = mapped_column(Integer, ForeignKey("billing_plan.id"), nullable=False)

    status: Mapped[SubscriptionStatus] = mapped_column(
        SQLEnum(SubscriptionStatus), default=SubscriptionStatus.ACTIVE
    )

    interval: Mapped[BillingInterval] = mapped_column(SQLEnum(BillingInterval), default=BillingInterval.MONTH)

    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Provider subscription/customer IDs
    provider_subscription_id: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    provider_customer_id: Mapped[str] = mapped_column(String(200), nullable=False)

    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False)
    canceled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default_factory=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class UsageRecord(Base):
    """Usage record for billing (USAGE_BASED model)."""

    __tablename__ = "usage_record"

    id: Mapped[int] = mapped_column(Integer, autoincrement=True, primary_key=True, init=False)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(UUID(as_uuid=True), default_factory=uuid7, unique=True)

    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("user.id"), nullable=False)

    unit_type: Mapped[UsageUnit] = mapped_column(SQLEnum(UsageUnit), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)

    # Resource metadata
    resource_id: Mapped[uuid_pkg.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True, default=None)
    metadata: Mapped[dict] = mapped_column(JSONB, default={})

    # Billing status
    is_charged: Mapped[bool] = mapped_column(Boolean, default=False)
    charged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
    provider_invoice_id: Mapped[str | None] = mapped_column(String(200), nullable=True, default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default_factory=lambda: datetime.now(UTC))


class TenantQuota(Base):
    """Quota and credit tracking for a tenant."""

    __tablename__ = "tenant_quota"

    id: Mapped[int] = mapped_column(Integer, autoincrement=True, primary_key=True, init=False)
    uuid: Mapped[uuid_pkg.UUID] = mapped_column(UUID(as_uuid=True), default_factory=uuid7, unique=True)

    tenant_id: Mapped[int] = mapped_column(Integer, ForeignKey("tenant.id"), nullable=False, unique=True, index=True)

    # For USAGE_BASED billing
    prepaid_credits: Mapped[float] = mapped_column(Float, default=0.0)

    # For SUBSCRIPTION billing (and optionally USAGE_BASED)
    monthly_limit: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    current_usage: Mapped[int] = mapped_column(Integer, default=0)

    # Automatic reset tracking
    last_reset: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default_factory=lambda: datetime.now(UTC)
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default_factory=lambda: datetime.now(UTC))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
