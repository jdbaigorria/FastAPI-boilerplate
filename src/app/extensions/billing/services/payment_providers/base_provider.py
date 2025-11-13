"""
Base payment provider interface.

All payment providers must implement this interface to ensure consistent behavior
across different payment gateways (Stripe, MercadoPago, etc.).
"""
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import UUID


class PaymentProviderInterface(ABC):
    """
    Abstract base class for payment providers.

    This interface defines the contract that all payment providers must implement
    to support subscriptions, one-time payments, and webhooks.
    """

    @abstractmethod
    async def create_customer(
        self,
        tenant_id: UUID,
        email: str,
        name: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """
        Create a customer in the payment provider.

        Args:
            tenant_id: The tenant's UUID
            email: Customer email address
            name: Customer name
            metadata: Optional metadata to attach to the customer

        Returns:
            str: The provider's customer ID
        """
        pass

    @abstractmethod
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
        """
        Create a checkout session for a subscription.

        Args:
            customer_id: The provider's customer ID
            price_id: The provider's price/plan ID
            plan_name: Human-readable plan name
            amount: Subscription amount
            interval: Billing interval (month, year)
            success_url: URL to redirect after successful payment
            cancel_url: URL to redirect if payment is cancelled
            metadata: Optional metadata to attach to the checkout

        Returns:
            dict: Contains checkout_url, session_id, and provider name
        """
        pass

    @abstractmethod
    async def create_onetime_checkout(
        self,
        customer_id: str,
        amount: Decimal,
        description: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create a checkout session for a one-time payment.

        Args:
            customer_id: The provider's customer ID
            amount: Payment amount
            description: Payment description
            success_url: URL to redirect after successful payment
            cancel_url: URL to redirect if payment is cancelled
            metadata: Optional metadata to attach to the checkout

        Returns:
            dict: Contains checkout_url, session_id, and provider name
        """
        pass

    @abstractmethod
    async def cancel_subscription(
        self,
        subscription_id: str,
        immediate: bool = False
    ) -> bool:
        """
        Cancel a subscription.

        Args:
            subscription_id: The provider's subscription ID
            immediate: If True, cancel immediately. If False, cancel at period end.

        Returns:
            bool: True if cancellation was successful
        """
        pass

    @abstractmethod
    async def verify_webhook(
        self,
        payload: bytes,
        signature: str,
        secret: str
    ) -> Dict[str, Any]:
        """
        Verify and parse a webhook from the payment provider.

        Args:
            payload: The raw webhook payload
            signature: The webhook signature (if applicable)
            secret: The webhook secret for verification

        Returns:
            dict: Parsed webhook event data

        Raises:
            ValueError: If webhook verification fails
        """
        pass

    @abstractmethod
    async def get_subscription_status(
        self,
        subscription_id: str
    ) -> Dict[str, Any]:
        """
        Get the current status of a subscription.

        Args:
            subscription_id: The provider's subscription ID

        Returns:
            dict: Contains status, next_payment_date, and other subscription info
        """
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """
        Get the name of the payment provider.

        Returns:
            str: Provider name (e.g., "stripe", "mercadopago")
        """
        pass
