"""Pydantic schemas for billing system."""

import uuid as uuid_pkg
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from .enums import BillingInterval, BillingType, PaymentProvider, SubscriptionStatus, UsageUnit


# ============================================================================
# Tenant Schemas
# ============================================================================


class TenantBase(BaseModel):
    """Base tenant schema."""

    name: str = Field(..., max_length=100)
    slug: str = Field(..., max_length=50)


class TenantCreate(TenantBase):
    """Schema for creating a tenant."""

    owner_user_id: int


class TenantRead(TenantBase):
    """Schema for reading a tenant."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: uuid_pkg.UUID
    owner_user_id: int
    is_active: bool
    created_at: datetime

    @field_serializer("created_at")
    def serialize_datetime(self, value: datetime | None, _info) -> str | None:
        return value.isoformat() if value else None


class TenantUpdate(BaseModel):
    """Schema for updating a tenant."""

    name: str | None = None
    is_active: bool | None = None


# ============================================================================
# Billing Plan Schemas
# ============================================================================


class BillingPlanBase(BaseModel):
    """Base billing plan schema."""

    name: str = Field(..., max_length=100)
    description: str | None = Field(None, max_length=500)
    billing_type: BillingType


class BillingPlanCreate(BillingPlanBase):
    """Schema for creating a billing plan."""

    # For SUBSCRIPTION
    price_monthly: float | None = None
    price_yearly: float | None = None

    # For USAGE_BASED
    unit_type: UsageUnit | None = None
    price_per_unit: float | None = None

    features: dict = Field(default_factory=dict)
    provider_ids: dict = Field(default_factory=dict)
    currencies: list = Field(default_factory=lambda: ["USD"])


class BillingPlanRead(BillingPlanBase):
    """Schema for reading a billing plan."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: uuid_pkg.UUID
    price_monthly: float | None
    price_yearly: float | None
    unit_type: UsageUnit | None
    price_per_unit: float | None
    features: dict
    provider_ids: dict
    currencies: list
    is_active: bool
    created_at: datetime

    @field_serializer("created_at")
    def serialize_datetime(self, value: datetime | None, _info) -> str | None:
        return value.isoformat() if value else None


class BillingPlanUpdate(BaseModel):
    """Schema for updating a billing plan."""

    name: str | None = None
    description: str | None = None
    price_monthly: float | None = None
    price_yearly: float | None = None
    price_per_unit: float | None = None
    features: dict | None = None
    provider_ids: dict | None = None
    is_active: bool | None = None


# ============================================================================
# Tenant Billing Config Schemas
# ============================================================================


class TenantBillingConfigBase(BaseModel):
    """Base tenant billing config schema."""

    billing_type: BillingType
    payment_provider: PaymentProvider = PaymentProvider.STRIPE
    currency: str = "USD"


class TenantBillingConfigCreate(TenantBillingConfigBase):
    """Schema for creating tenant billing config."""

    tenant_id: int
    provider_config: dict = Field(default_factory=dict)


class TenantBillingConfigRead(TenantBillingConfigBase):
    """Schema for reading tenant billing config."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: uuid_pkg.UUID
    tenant_id: int
    provider_config: dict
    created_at: datetime

    @field_serializer("created_at")
    def serialize_datetime(self, value: datetime | None, _info) -> str | None:
        return value.isoformat() if value else None


class TenantBillingConfigUpdate(BaseModel):
    """Schema for updating tenant billing config."""

    billing_type: BillingType | None = None
    payment_provider: PaymentProvider | None = None
    provider_config: dict | None = None
    currency: str | None = None


# ============================================================================
# Subscription Schemas
# ============================================================================


class TenantSubscriptionBase(BaseModel):
    """Base subscription schema."""

    pass


class TenantSubscriptionCreate(TenantSubscriptionBase):
    """Schema for creating a subscription."""

    tenant_id: int
    plan_id: int
    interval: BillingInterval
    current_period_start: datetime
    current_period_end: datetime
    provider_subscription_id: str
    provider_customer_id: str
    status: SubscriptionStatus = SubscriptionStatus.ACTIVE


class TenantSubscriptionRead(TenantSubscriptionBase):
    """Schema for reading a subscription."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: uuid_pkg.UUID
    tenant_id: int
    plan_id: int
    status: SubscriptionStatus
    interval: BillingInterval
    current_period_start: datetime
    current_period_end: datetime
    provider_subscription_id: str
    provider_customer_id: str
    cancel_at_period_end: bool
    canceled_at: datetime | None
    created_at: datetime

    @field_serializer("current_period_start", "current_period_end", "canceled_at", "created_at")
    def serialize_datetime(self, value: datetime | None, _info) -> str | None:
        return value.isoformat() if value else None


class TenantSubscriptionUpdate(BaseModel):
    """Schema for updating a subscription."""

    status: SubscriptionStatus | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    cancel_at_period_end: bool | None = None
    canceled_at: datetime | None = None


# ============================================================================
# Usage Record Schemas
# ============================================================================


class UsageRecordBase(BaseModel):
    """Base usage record schema."""

    unit_type: UsageUnit
    quantity: int = 1


class UsageRecordCreate(UsageRecordBase):
    """Schema for creating a usage record."""

    tenant_id: int
    user_id: int
    unit_price: float
    total_amount: float
    resource_id: uuid_pkg.UUID | None = None
    metadata: dict = Field(default_factory=dict)


class UsageRecordRead(UsageRecordBase):
    """Schema for reading a usage record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: uuid_pkg.UUID
    tenant_id: int
    user_id: int
    unit_price: float
    total_amount: float
    resource_id: uuid_pkg.UUID | None
    metadata: dict
    is_charged: bool
    charged_at: datetime | None
    provider_invoice_id: str | None
    created_at: datetime

    @field_serializer("charged_at", "created_at")
    def serialize_datetime(self, value: datetime | None, _info) -> str | None:
        return value.isoformat() if value else None


class UsageRecordUpdate(BaseModel):
    """Schema for updating a usage record."""

    is_charged: bool | None = None
    charged_at: datetime | None = None
    provider_invoice_id: str | None = None


# ============================================================================
# Tenant Quota Schemas
# ============================================================================


class TenantQuotaBase(BaseModel):
    """Base tenant quota schema."""

    pass


class TenantQuotaCreate(TenantQuotaBase):
    """Schema for creating tenant quota."""

    tenant_id: int
    prepaid_credits: float = 0.0
    monthly_limit: int | None = None
    current_usage: int = 0


class TenantQuotaRead(TenantQuotaBase):
    """Schema for reading tenant quota."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: uuid_pkg.UUID
    tenant_id: int
    prepaid_credits: float
    monthly_limit: int | None
    current_usage: int
    last_reset: datetime
    created_at: datetime

    @field_serializer("last_reset", "created_at")
    def serialize_datetime(self, value: datetime | None, _info) -> str | None:
        return value.isoformat() if value else None


class TenantQuotaUpdate(BaseModel):
    """Schema for updating tenant quota."""

    prepaid_credits: float | None = None
    monthly_limit: int | None = None
    current_usage: int | None = None
    last_reset: datetime | None = None


# ============================================================================
# API Request/Response Schemas
# ============================================================================


class CheckoutRequest(BaseModel):
    """Request schema for creating a checkout session."""

    plan_id: int
    interval: BillingInterval = BillingInterval.MONTH
    success_url: str
    cancel_url: str


class CheckoutResponse(BaseModel):
    """Response schema for checkout session."""

    checkout_url: str
    session_id: str


class BillingStatusResponse(BaseModel):
    """Response schema for billing status."""

    has_active_subscription: bool
    subscription: TenantSubscriptionRead | None = None
    quota: TenantQuotaRead | None = None
    plan: BillingPlanRead | None = None


class CanUseResourceRequest(BaseModel):
    """Request schema for checking resource availability."""

    unit_type: UsageUnit
    quantity: int = 1


class CanUseResourceResponse(BaseModel):
    """Response schema for resource availability check."""

    allowed: bool
    reason: str | None = None
    remaining_quota: int | float | None = None


class RecordUsageRequest(BaseModel):
    """Request schema for recording usage."""

    unit_type: UsageUnit
    quantity: int = 1
    resource_id: uuid_pkg.UUID | None = None
    metadata: dict = Field(default_factory=dict)


class RecordUsageResponse(BaseModel):
    """Response schema for recording usage."""

    success: bool
    usage_record_id: int | None = None
    remaining_quota: int | float | None = None
