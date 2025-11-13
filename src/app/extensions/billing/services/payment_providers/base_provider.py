"""Base abstract class for payment providers."""

from abc import ABC, abstractmethod
from typing import Any


class BasePaymentProvider(ABC):
    """Abstract base class for payment providers (Stripe, MercadoPago, etc.)."""

    def __init__(self, api_key: str, **config):
        """
        Initialize payment provider.

        Args:
            api_key: API key for the provider
            **config: Additional provider-specific configuration
        """
        self.api_key = api_key
        self.config = config

    @abstractmethod
    async def create_customer(self, email: str, name: str, metadata: dict | None = None) -> dict[str, Any]:
        """
        Create a customer in the payment provider.

        Args:
            email: Customer email
            name: Customer name
            metadata: Additional metadata

        Returns:
            dict containing customer_id and other relevant data
        """
        pass

    @abstractmethod
    async def create_checkout_session(
        self,
        customer_id: str,
        price_id: str,
        success_url: str,
        cancel_url: str,
        metadata: dict | None = None,
    ) -> dict[str, Any]:
        """
        Create a checkout session for subscription payment.

        Args:
            customer_id: Customer ID in the provider
            price_id: Price/plan ID in the provider
            success_url: URL to redirect on success
            cancel_url: URL to redirect on cancellation
            metadata: Additional metadata

        Returns:
            dict containing checkout_url and session_id
        """
        pass

    @abstractmethod
    async def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        """
        Get subscription details.

        Args:
            subscription_id: Subscription ID in the provider

        Returns:
            dict containing subscription details
        """
        pass

    @abstractmethod
    async def cancel_subscription(self, subscription_id: str, immediately: bool = False) -> dict[str, Any]:
        """
        Cancel a subscription.

        Args:
            subscription_id: Subscription ID in the provider
            immediately: If True, cancel immediately; otherwise at period end

        Returns:
            dict containing cancellation details
        """
        pass

    @abstractmethod
    async def verify_webhook(self, payload: bytes, signature: str) -> dict[str, Any]:
        """
        Verify and parse webhook payload.

        Args:
            payload: Raw webhook payload
            signature: Webhook signature for verification

        Returns:
            dict containing parsed event data
        """
        pass

    @abstractmethod
    async def create_payment_intent(
        self, amount: float, currency: str, customer_id: str, metadata: dict | None = None
    ) -> dict[str, Any]:
        """
        Create a one-time payment intent (for usage-based billing).

        Args:
            amount: Amount to charge
            currency: Currency code (USD, EUR, etc.)
            customer_id: Customer ID in the provider
            metadata: Additional metadata

        Returns:
            dict containing payment intent details
        """
        pass
