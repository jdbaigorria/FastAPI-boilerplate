"""
Enums for billing extension.
"""
from enum import Enum


class PaymentProvider(str, Enum):
    """Supported payment providers"""
    STRIPE = "stripe"
    MERCADOPAGO = "mercadopago"


class SubscriptionStatus(str, Enum):
    """Subscription status"""
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELED = "canceled"
    INCOMPLETE = "incomplete"
    TRIALING = "trialing"
    UNKNOWN = "unknown"


class BillingInterval(str, Enum):
    """Billing interval for subscriptions"""
    MONTH = "month"
    YEAR = "year"
