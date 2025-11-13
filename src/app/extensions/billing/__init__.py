"""
Billing Extension for FastAPI Boilerplate.

This extension provides a complete billing system with support for:
- Usage-based billing (pay-per-use)
- Subscription billing (coming soon)
- Multiple payment providers (Stripe, MercadoPago)
- Credits management
- Usage tracking and history
"""

from .services.billing import (
    BaseBillingService,
    UsageBasedBillingService,
    InsufficientCreditsError,
    BillingServiceFactory,
)
from .services.payment_providers import (
    BasePaymentProvider,
    StripeProvider,
    MercadoPagoProvider,
    PaymentProviderFactory,
)
from .models import (
    BillingPlan,
    TenantQuota,
    UsageRecord,
    TenantBillingConfig,
)
from .enums import (
    BillingType,
    UsageUnit,
)
from .schemas import (
    BuyCreditsRequest,
    UpdateBillingConfigRequest,
    UsageRecordResponse,
    CreditsResponse,
    CheckoutSessionResponse,
    BillingStatusResponse,
    UsageHistoryResponse,
    BillingPlanResponse,
    QuotaCheckResponse,
)

__all__ = [
    # Services
    "BaseBillingService",
    "UsageBasedBillingService",
    "InsufficientCreditsError",
    "BillingServiceFactory",
    # Payment Providers
    "BasePaymentProvider",
    "StripeProvider",
    "MercadoPagoProvider",
    "PaymentProviderFactory",
    # Models
    "BillingPlan",
    "TenantQuota",
    "UsageRecord",
    "TenantBillingConfig",
    # Enums
    "BillingType",
    "UsageUnit",
    # Schemas
    "BuyCreditsRequest",
    "UpdateBillingConfigRequest",
    "UsageRecordResponse",
    "CreditsResponse",
    "CheckoutSessionResponse",
    "BillingStatusResponse",
    "UsageHistoryResponse",
    "BillingPlanResponse",
    "QuotaCheckResponse",
]
