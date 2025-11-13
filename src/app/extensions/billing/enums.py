"""Enumerations for billing system."""

from enum import Enum


class BillingType(str, Enum):
    """Billing model types."""

    SUBSCRIPTION = "subscription"  # Recurring payment (Netflix-style)
    USAGE_BASED = "usage_based"  # Pay-per-use (AWS-style)
    HYBRID = "hybrid"  # Base plan + overage (future)


class PaymentProvider(str, Enum):
    """Supported payment providers."""

    STRIPE = "stripe"
    MERCADOPAGO = "mercadopago"


class SubscriptionStatus(str, Enum):
    """Subscription lifecycle states."""

    ACTIVE = "active"
    CANCELED = "canceled"
    PAST_DUE = "past_due"
    TRIALING = "trialing"
    INCOMPLETE = "incomplete"
    INCOMPLETE_EXPIRED = "incomplete_expired"
    UNPAID = "unpaid"


class UsageUnit(str, Enum):
    """Billable usage units."""

    SURVEY = "survey"
    GENERATION = "generation"
    API_CALL = "api_call"
    QUESTION = "question"
    ANSWER = "answer"
    CREDIT = "credit"


class BillingInterval(str, Enum):
    """Billing interval for subscriptions."""

    MONTH = "month"
    YEAR = "year"
