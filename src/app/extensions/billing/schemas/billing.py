from pydantic import BaseModel, Field, ConfigDict
from uuid import UUID
from datetime import datetime
from typing import Optional, List

from ..enums import BillingType, UsageUnit


# Request schemas

class BuyCreditsRequest(BaseModel):
    """Request para comprar créditos"""
    plan_id: UUID
    amount: float = Field(..., gt=0, description="Amount of credits to buy")
    success_url: str
    cancel_url: str


class UpdateBillingConfigRequest(BaseModel):
    """Request para actualizar configuración de billing"""
    billing_type: BillingType
    active_provider: Optional[str] = None
    currency: Optional[str] = "USD"


# Response schemas

class UsageRecordResponse(BaseModel):
    """Respuesta de un registro de uso"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    unit_type: UsageUnit
    quantity: int
    amount: float
    created_at: datetime
    resource_id: Optional[UUID] = None


class CreditsResponse(BaseModel):
    """Respuesta del balance de créditos"""
    billing_type: str
    available_credits: float
    current_usage: int
    last_reset: Optional[str] = None
    recent_usage: List[dict]


class CheckoutSessionResponse(BaseModel):
    """Respuesta de sesión de checkout"""
    checkout_url: str
    session_id: str
    provider: str


class BillingStatusResponse(BaseModel):
    """Respuesta del estado de billing"""
    billing_type: BillingType
    available_credits: float
    current_usage: int
    last_reset: Optional[datetime] = None


class UsageHistoryResponse(BaseModel):
    """Respuesta del historial de uso"""
    records: List[UsageRecordResponse]
    total: int


class BillingPlanResponse(BaseModel):
    """Respuesta de un plan de billing"""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: Optional[str] = None
    billing_type: BillingType
    monthly_price: float
    annual_price: float
    is_recurring: bool
    unit_type: Optional[UsageUnit] = None
    price_per_unit: float
    max_usage_limit: Optional[int] = None
    features: dict
    is_active: bool
    created_at: datetime


class QuotaCheckResponse(BaseModel):
    """Respuesta de verificación de quota"""
    can_use: bool
    required_credits: float
    available_credits: float
    message: Optional[str] = None
