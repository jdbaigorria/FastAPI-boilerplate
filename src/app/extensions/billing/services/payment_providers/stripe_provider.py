"""
Stripe payment provider implementation.

Docs: https://stripe.com/docs/api
"""
import logging
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import UUID

try:
    import stripe
except ImportError:
    stripe = None

from .base_provider import PaymentProviderInterface

logger = logging.getLogger(__name__)


class StripeProvider(PaymentProviderInterface):
    """
    Implementation of Stripe as a payment provider.
    """

    def __init__(self, api_key: str = None):
        if stripe is None:
            raise ImportError("stripe package is required. Install with: pip install stripe")

        # Initialize Stripe with API key from settings
        from .....core.config import settings
        stripe.api_key = api_key or settings.STRIPE_SECRET_KEY

    async def create_customer(
        self,
        tenant_id: UUID,
        email: str,
        name: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """Create customer in Stripe"""
        logger.info(f"Creating Stripe customer for tenant {tenant_id}")

        customer_metadata = metadata or {}
        customer_metadata["tenant_id"] = str(tenant_id)

        customer = stripe.Customer.create(
            email=email,
            name=name,
            metadata=customer_metadata
        )

        return customer.id

    async def create_subscription_checkout(
        self,
        customer_id: str,
        price_id: str,
        plan_name: str,
        amount: Decimal,
        interval: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Create Stripe Checkout Session for subscription"""
        logger.info(f"Creating Stripe subscription checkout for {customer_id}")

        session = stripe.checkout.Session.create(
            customer=customer_id,
            payment_method_types=["card"],
            line_items=[{
                "price": price_id,
                "quantity": 1,
            }],
            mode="subscription",
            success_url=success_url,
            cancel_url=cancel_url,
            metadata=metadata or {}
        )

        return {
            "checkout_url": session.url,
            "session_id": session.id,
            "provider": "stripe"
        }

    async def create_onetime_checkout(
        self,
        customer_id: str,
        amount: Decimal,
        description: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Create Stripe Checkout Session for one-time payment"""
        logger.info(f"Creating Stripe one-time checkout for {customer_id}")

        # Convert amount to cents for Stripe
        amount_cents = int(amount * 100)

        session = stripe.checkout.Session.create(
            customer=customer_id,
            payment_method_types=["card"],
            line_items=[{
                "price_data": {
                    "currency": metadata.get("currency", "usd"),
                    "product_data": {
                        "name": description,
                    },
                    "unit_amount": amount_cents,
                },
                "quantity": 1,
            }],
            mode="payment",
            success_url=success_url,
            cancel_url=cancel_url,
            metadata=metadata or {}
        )

        return {
            "checkout_url": session.url,
            "session_id": session.id,
            "provider": "stripe"
        }

    async def cancel_subscription(
        self,
        subscription_id: str,
        immediate: bool = False
    ) -> bool:
        """Cancel subscription in Stripe"""
        logger.info(f"Canceling Stripe subscription {subscription_id}")

        try:
            if immediate:
                stripe.Subscription.delete(subscription_id)
            else:
                stripe.Subscription.modify(
                    subscription_id,
                    cancel_at_period_end=True
                )
            return True
        except Exception as e:
            logger.error(f"Failed to cancel Stripe subscription: {e}")
            return False

    async def verify_webhook(
        self,
        payload: bytes,
        signature: str,
        secret: str
    ) -> Dict[str, Any]:
        """Verify and parse Stripe webhook"""
        try:
            event = stripe.Webhook.construct_event(
                payload, signature, secret
            )
            return event
        except ValueError as e:
            logger.error(f"Invalid Stripe webhook payload: {e}")
            raise ValueError(f"Invalid payload: {e}")
        except stripe.error.SignatureVerificationError as e:
            logger.error(f"Invalid Stripe webhook signature: {e}")
            raise ValueError(f"Invalid signature: {e}")

    async def get_subscription_status(
        self,
        subscription_id: str
    ) -> Dict[str, Any]:
        """Get subscription status from Stripe"""
        try:
            subscription = stripe.Subscription.retrieve(subscription_id)

            return {
                "status": subscription.status,
                "next_payment_date": subscription.current_period_end,
                "raw_status": subscription.status
            }
        except Exception as e:
            logger.error(f"Failed to get Stripe subscription status: {e}")
            raise

    def get_provider_name(self) -> str:
        """Return provider name"""
        return "stripe"
