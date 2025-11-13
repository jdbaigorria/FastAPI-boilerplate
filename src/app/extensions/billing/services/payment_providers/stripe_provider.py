"""Stripe payment provider implementation."""

from typing import Any

import stripe

from .base_provider import BasePaymentProvider


class StripeProvider(BasePaymentProvider):
    """Stripe payment provider implementation."""

    def __init__(self, api_key: str, **config):
        """
        Initialize Stripe provider.

        Args:
            api_key: Stripe API key (secret key)
            **config: Additional configuration (webhook_secret, etc.)
        """
        super().__init__(api_key, **config)
        stripe.api_key = api_key
        self.webhook_secret = config.get("webhook_secret")

    async def create_customer(self, email: str, name: str, metadata: dict | None = None) -> dict[str, Any]:
        """
        Create a customer in Stripe.

        Args:
            email: Customer email
            name: Customer name
            metadata: Additional metadata

        Returns:
            dict containing customer_id and other data
        """
        customer = stripe.Customer.create(email=email, name=name, metadata=metadata or {})

        return {"customer_id": customer.id, "email": customer.email, "name": customer.name}

    async def create_checkout_session(
        self,
        customer_id: str,
        price_id: str,
        success_url: str,
        cancel_url: str,
        metadata: dict | None = None,
    ) -> dict[str, Any]:
        """
        Create a Stripe Checkout session for subscription.

        Args:
            customer_id: Stripe customer ID
            price_id: Stripe price ID
            success_url: URL to redirect on success
            cancel_url: URL to redirect on cancellation
            metadata: Additional metadata

        Returns:
            dict containing checkout_url and session_id
        """
        session = stripe.checkout.Session.create(
            customer=customer_id,
            payment_method_types=["card"],
            line_items=[{"price": price_id, "quantity": 1}],
            mode="subscription",
            success_url=success_url,
            cancel_url=cancel_url,
            metadata=metadata or {},
        )

        return {"checkout_url": session.url, "session_id": session.id}

    async def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        """
        Get Stripe subscription details.

        Args:
            subscription_id: Stripe subscription ID

        Returns:
            dict containing subscription details
        """
        subscription = stripe.Subscription.retrieve(subscription_id)

        return {
            "subscription_id": subscription.id,
            "customer_id": subscription.customer,
            "status": subscription.status,
            "current_period_start": subscription.current_period_start,
            "current_period_end": subscription.current_period_end,
            "cancel_at_period_end": subscription.cancel_at_period_end,
            "canceled_at": subscription.canceled_at,
            "items": [
                {"price_id": item.price.id, "quantity": item.quantity} for item in subscription["items"]["data"]
            ],
        }

    async def cancel_subscription(self, subscription_id: str, immediately: bool = False) -> dict[str, Any]:
        """
        Cancel a Stripe subscription.

        Args:
            subscription_id: Stripe subscription ID
            immediately: If True, cancel immediately; otherwise at period end

        Returns:
            dict containing cancellation details
        """
        if immediately:
            subscription = stripe.Subscription.delete(subscription_id)
        else:
            subscription = stripe.Subscription.modify(subscription_id, cancel_at_period_end=True)

        return {
            "subscription_id": subscription.id,
            "status": subscription.status,
            "canceled_at": subscription.canceled_at,
            "cancel_at_period_end": subscription.cancel_at_period_end,
        }

    async def verify_webhook(self, payload: bytes, signature: str) -> dict[str, Any]:
        """
        Verify and parse Stripe webhook payload.

        Args:
            payload: Raw webhook payload
            signature: Stripe signature header

        Returns:
            dict containing parsed event data

        Raises:
            stripe.error.SignatureVerificationError: If signature is invalid
        """
        if not self.webhook_secret:
            raise ValueError("Webhook secret not configured")

        event = stripe.Webhook.construct_event(payload, signature, self.webhook_secret)

        return {
            "event_id": event.id,
            "event_type": event.type,
            "data": event.data.object,
            "created": event.created,
        }

    async def create_payment_intent(
        self, amount: float, currency: str, customer_id: str, metadata: dict | None = None
    ) -> dict[str, Any]:
        """
        Create a Stripe payment intent for one-time payment.

        Args:
            amount: Amount in smallest currency unit (cents for USD)
            currency: Currency code (usd, eur, etc.)
            customer_id: Stripe customer ID
            metadata: Additional metadata

        Returns:
            dict containing payment intent details
        """
        # Convert amount to cents (Stripe expects smallest currency unit)
        amount_cents = int(amount * 100)

        payment_intent = stripe.PaymentIntent.create(
            amount=amount_cents,
            currency=currency.lower(),
            customer=customer_id,
            metadata=metadata or {},
            automatic_payment_methods={"enabled": True},
        )

        return {
            "payment_intent_id": payment_intent.id,
            "client_secret": payment_intent.client_secret,
            "status": payment_intent.status,
            "amount": payment_intent.amount,
            "currency": payment_intent.currency,
        }

    async def get_customer(self, customer_id: str) -> dict[str, Any]:
        """
        Get Stripe customer details.

        Args:
            customer_id: Stripe customer ID

        Returns:
            dict containing customer details
        """
        customer = stripe.Customer.retrieve(customer_id)

        return {
            "customer_id": customer.id,
            "email": customer.email,
            "name": customer.name,
            "metadata": customer.metadata,
        }
