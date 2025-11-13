"""Base abstract class for billing services."""

from abc import ABC, abstractmethod
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession


class BaseBillingService(ABC):
    """Abstract base class for billing services (subscription, usage-based, hybrid)."""

    def __init__(self, db: AsyncSession, payment_provider: Any):
        """
        Initialize billing service.

        Args:
            db: Database session
            payment_provider: Payment provider instance
        """
        self.db = db
        self.payment_provider = payment_provider

    @abstractmethod
    async def create_checkout_session(
        self, tenant_id: int, plan_id: int, success_url: str, cancel_url: str, **kwargs
    ) -> dict[str, Any]:
        """
        Create a checkout session for the tenant.

        Args:
            tenant_id: Tenant ID
            plan_id: Billing plan ID
            success_url: URL to redirect on success
            cancel_url: URL to redirect on cancellation
            **kwargs: Additional parameters (interval, etc.)

        Returns:
            dict containing checkout_url and session_id
        """
        pass

    @abstractmethod
    async def get_billing_status(self, tenant_id: int) -> dict[str, Any]:
        """
        Get current billing status for a tenant.

        Args:
            tenant_id: Tenant ID

        Returns:
            dict containing subscription/quota status
        """
        pass

    @abstractmethod
    async def can_use_resource(self, tenant_id: int, unit_type: str, quantity: int = 1) -> dict[str, Any]:
        """
        Check if tenant can use a resource.

        Args:
            tenant_id: Tenant ID
            unit_type: Type of resource (survey, api_call, etc.)
            quantity: Quantity to check

        Returns:
            dict with allowed (bool) and reason/remaining_quota
        """
        pass

    @abstractmethod
    async def record_usage(
        self, tenant_id: int, user_id: int, unit_type: str, quantity: int = 1, **kwargs
    ) -> dict[str, Any]:
        """
        Record resource usage.

        Args:
            tenant_id: Tenant ID
            user_id: User ID who used the resource
            unit_type: Type of resource
            quantity: Quantity used
            **kwargs: Additional metadata (resource_id, etc.)

        Returns:
            dict with success status and remaining quota
        """
        pass

    @abstractmethod
    async def handle_webhook_event(self, event: dict[str, Any]) -> dict[str, Any]:
        """
        Handle webhook events from payment provider.

        Args:
            event: Parsed webhook event

        Returns:
            dict with processing result
        """
        pass

    @abstractmethod
    async def cancel_subscription(self, tenant_id: int, immediately: bool = False) -> dict[str, Any]:
        """
        Cancel tenant subscription.

        Args:
            tenant_id: Tenant ID
            immediately: If True, cancel immediately; otherwise at period end

        Returns:
            dict with cancellation result
        """
        pass
