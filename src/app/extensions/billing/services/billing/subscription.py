"""Subscription-based billing service implementation."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from ...crud import (
    crud_billing_plans,
    crud_tenant_billing_configs,
    crud_tenant_quotas,
    crud_tenant_subscriptions,
    crud_tenants,
    crud_usage_records,
)
from ...enums import BillingInterval, SubscriptionStatus
from ...schemas import TenantQuotaCreate, TenantSubscriptionCreate, UsageRecordCreate
from .base_billing import BaseBillingService


class SubscriptionBillingService(BaseBillingService):
    """Subscription-based billing service (Netflix-style)."""

    async def create_checkout_session(
        self, tenant_id: int, plan_id: int, success_url: str, cancel_url: str, **kwargs
    ) -> dict[str, Any]:
        """
        Create a checkout session for subscription.

        Args:
            tenant_id: Tenant ID
            plan_id: Billing plan ID
            success_url: Redirect URL on success
            cancel_url: Redirect URL on cancellation
            **kwargs: interval (BillingInterval)

        Returns:
            dict with checkout_url and session_id
        """
        interval = kwargs.get("interval", BillingInterval.MONTH)

        # Get tenant
        tenant = await crud_tenants.get(db=self.db, id=tenant_id)
        if not tenant:
            raise ValueError(f"Tenant {tenant_id} not found")

        # Get billing plan
        plan = await crud_billing_plans.get(db=self.db, id=plan_id, is_deleted=False)
        if not plan:
            raise ValueError(f"Billing plan {plan_id} not found")

        # Get or create billing config
        config = await crud_tenant_billing_configs.get(db=self.db, tenant_id=tenant_id)
        if not config:
            raise ValueError(f"Tenant {tenant_id} has no billing configuration")

        # Get or create customer in payment provider
        customer_id = config.get("provider_config", {}).get("stripe", {}).get("customer_id")
        if not customer_id:
            # Create customer in Stripe
            customer_data = await self.payment_provider.create_customer(
                email=tenant.get("owner_email", f"owner-{tenant_id}@example.com"),
                name=tenant["name"],
                metadata={"tenant_id": str(tenant_id)},
            )
            customer_id = customer_data["customer_id"]

            # Update config with customer ID
            provider_config = config.get("provider_config", {})
            provider_config.setdefault("stripe", {})["customer_id"] = customer_id
            await crud_tenant_billing_configs.update(
                db=self.db, object={"provider_config": provider_config}, id=config["id"]
            )

        # Get price ID from plan
        price_key = "monthly" if interval == BillingInterval.MONTH else "yearly"
        price_id = plan.get("provider_ids", {}).get("stripe", {}).get(price_key)
        if not price_id:
            raise ValueError(f"Plan {plan_id} missing Stripe price ID for {interval}")

        # Create checkout session
        checkout_data = await self.payment_provider.create_checkout_session(
            customer_id=customer_id,
            price_id=price_id,
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={"tenant_id": str(tenant_id), "plan_id": str(plan_id), "interval": interval.value},
        )

        return checkout_data

    async def get_billing_status(self, tenant_id: int) -> dict[str, Any]:
        """
        Get current billing status for tenant.

        Args:
            tenant_id: Tenant ID

        Returns:
            dict with subscription and quota status
        """
        # Get active subscription
        subscription = await crud_tenant_subscriptions.get(
            db=self.db, tenant_id=tenant_id, status=SubscriptionStatus.ACTIVE
        )

        # Get quota
        quota = await crud_tenant_quotas.get(db=self.db, tenant_id=tenant_id)

        # Get plan if subscription exists
        plan = None
        if subscription:
            plan = await crud_billing_plans.get(db=self.db, id=subscription["plan_id"])

        return {
            "has_active_subscription": subscription is not None and subscription["status"] == "active",
            "subscription": subscription,
            "quota": quota,
            "plan": plan,
        }

    async def can_use_resource(self, tenant_id: int, unit_type: str, quantity: int = 1) -> dict[str, Any]:
        """
        Check if tenant can use resource based on subscription quota.

        Args:
            tenant_id: Tenant ID
            unit_type: Resource type (not used in subscription, all resources counted equally)
            quantity: Quantity to check

        Returns:
            dict with allowed status and remaining quota
        """
        # Get quota
        quota = await crud_tenant_quotas.get(db=self.db, tenant_id=tenant_id)
        if not quota:
            return {"allowed": False, "reason": "No quota found for tenant", "remaining_quota": 0}

        # Check if we need to reset monthly quota
        await self._reset_quota_if_needed(tenant_id, quota)

        # Refresh quota after potential reset
        quota = await crud_tenant_quotas.get(db=self.db, tenant_id=tenant_id)

        # Check if within monthly limit
        monthly_limit = quota.get("monthly_limit")
        if monthly_limit is None:
            # No limit set (unlimited plan?)
            return {"allowed": True, "reason": None, "remaining_quota": None}

        current_usage = quota.get("current_usage", 0)
        remaining = monthly_limit - current_usage

        if current_usage + quantity > monthly_limit:
            return {"allowed": False, "reason": "Monthly quota exceeded", "remaining_quota": remaining}

        return {"allowed": True, "reason": None, "remaining_quota": remaining - quantity}

    async def record_usage(
        self, tenant_id: int, user_id: int, unit_type: str, quantity: int = 1, **kwargs
    ) -> dict[str, Any]:
        """
        Record resource usage and decrement quota.

        Args:
            tenant_id: Tenant ID
            user_id: User ID who used the resource
            unit_type: Resource type
            quantity: Quantity used
            **kwargs: resource_id, metadata

        Returns:
            dict with success status and remaining quota
        """
        # Check if can use
        can_use = await self.can_use_resource(tenant_id, unit_type, quantity)
        if not can_use["allowed"]:
            raise ValueError(can_use["reason"])

        # Get quota
        quota = await crud_tenant_quotas.get(db=self.db, tenant_id=tenant_id)

        # Increment usage
        new_usage = quota.get("current_usage", 0) + quantity
        await crud_tenant_quotas.update(db=self.db, object={"current_usage": new_usage}, id=quota["id"])

        # Create usage record for tracking (not charged in subscription model)
        usage_record = UsageRecordCreate(
            tenant_id=tenant_id,
            user_id=user_id,
            unit_type=unit_type,
            quantity=quantity,
            unit_price=0.0,  # Free in subscription model
            total_amount=0.0,
            resource_id=kwargs.get("resource_id"),
            metadata=kwargs.get("metadata", {}),
        )
        created_record = await crud_usage_records.create(db=self.db, object=usage_record)

        monthly_limit = quota.get("monthly_limit")
        remaining = (monthly_limit - new_usage) if monthly_limit else None

        return {"success": True, "usage_record_id": created_record["id"], "remaining_quota": remaining}

    async def handle_webhook_event(self, event: dict[str, Any]) -> dict[str, Any]:
        """
        Handle Stripe webhook events.

        Args:
            event: Parsed webhook event from Stripe

        Returns:
            dict with processing result
        """
        event_type = event["event_type"]
        data = event["data"]

        if event_type == "checkout.session.completed":
            # Extract metadata
            metadata = data.get("metadata", {})
            tenant_id = int(metadata.get("tenant_id"))
            plan_id = int(metadata.get("plan_id"))
            interval = metadata.get("interval", "month")

            # Get subscription from Stripe
            subscription_id = data.get("subscription")
            subscription_data = await self.payment_provider.get_subscription(subscription_id)

            # Create subscription in our DB
            now = datetime.now(UTC)
            period_start = datetime.fromtimestamp(subscription_data["current_period_start"], UTC)
            period_end = datetime.fromtimestamp(subscription_data["current_period_end"], UTC)

            subscription = TenantSubscriptionCreate(
                tenant_id=tenant_id,
                plan_id=plan_id,
                interval=BillingInterval(interval),
                current_period_start=period_start,
                current_period_end=period_end,
                provider_subscription_id=subscription_id,
                provider_customer_id=subscription_data["customer_id"],
                status=SubscriptionStatus(subscription_data["status"]),
            )
            await crud_tenant_subscriptions.create(db=self.db, object=subscription)

            # Create or update quota
            plan = await crud_billing_plans.get(db=self.db, id=plan_id)
            monthly_limit = plan.get("features", {}).get("monthly_limit")

            existing_quota = await crud_tenant_quotas.get(db=self.db, tenant_id=tenant_id)
            if existing_quota:
                await crud_tenant_quotas.update(
                    db=self.db,
                    object={"monthly_limit": monthly_limit, "current_usage": 0, "last_reset": now},
                    id=existing_quota["id"],
                )
            else:
                quota = TenantQuotaCreate(
                    tenant_id=tenant_id, monthly_limit=monthly_limit, current_usage=0, prepaid_credits=0.0
                )
                await crud_tenant_quotas.create(db=self.db, object=quota)

            return {"status": "success", "action": "subscription_created"}

        elif event_type == "customer.subscription.updated":
            subscription_id = data.get("id")
            subscription_data = await self.payment_provider.get_subscription(subscription_id)

            # Update subscription in DB
            db_subscription = await crud_tenant_subscriptions.get(
                db=self.db, provider_subscription_id=subscription_id
            )
            if db_subscription:
                period_start = datetime.fromtimestamp(subscription_data["current_period_start"], UTC)
                period_end = datetime.fromtimestamp(subscription_data["current_period_end"], UTC)

                await crud_tenant_subscriptions.update(
                    db=self.db,
                    object={
                        "status": SubscriptionStatus(subscription_data["status"]),
                        "current_period_start": period_start,
                        "current_period_end": period_end,
                        "cancel_at_period_end": subscription_data["cancel_at_period_end"],
                        "canceled_at": (
                            datetime.fromtimestamp(subscription_data["canceled_at"], UTC)
                            if subscription_data.get("canceled_at")
                            else None
                        ),
                    },
                    id=db_subscription["id"],
                )

            return {"status": "success", "action": "subscription_updated"}

        elif event_type == "customer.subscription.deleted":
            subscription_id = data.get("id")
            db_subscription = await crud_tenant_subscriptions.get(
                db=self.db, provider_subscription_id=subscription_id
            )
            if db_subscription:
                await crud_tenant_subscriptions.update(
                    db=self.db,
                    object={"status": SubscriptionStatus.CANCELED, "canceled_at": datetime.now(UTC)},
                    id=db_subscription["id"],
                )

            return {"status": "success", "action": "subscription_canceled"}

        return {"status": "ignored", "event_type": event_type}

    async def cancel_subscription(self, tenant_id: int, immediately: bool = False) -> dict[str, Any]:
        """
        Cancel tenant subscription.

        Args:
            tenant_id: Tenant ID
            immediately: If True, cancel now; otherwise at period end

        Returns:
            dict with cancellation result
        """
        # Get active subscription
        subscription = await crud_tenant_subscriptions.get(
            db=self.db, tenant_id=tenant_id, status=SubscriptionStatus.ACTIVE
        )
        if not subscription:
            raise ValueError("No active subscription found")

        # Cancel in payment provider
        cancel_data = await self.payment_provider.cancel_subscription(
            subscription["provider_subscription_id"], immediately=immediately
        )

        # Update in DB
        update_data = {"cancel_at_period_end": not immediately}
        if immediately:
            update_data["status"] = SubscriptionStatus.CANCELED
            update_data["canceled_at"] = datetime.now(UTC)

        await crud_tenant_subscriptions.update(db=self.db, object=update_data, id=subscription["id"])

        return {"success": True, "canceled_immediately": immediately, "cancel_at_period_end": not immediately}

    async def _reset_quota_if_needed(self, tenant_id: int, quota: dict) -> None:
        """
        Reset monthly quota if needed.

        Args:
            tenant_id: Tenant ID
            quota: Current quota data
        """
        last_reset = quota.get("last_reset")
        if not last_reset:
            return

        # Check if a month has passed
        now = datetime.now(UTC)
        if isinstance(last_reset, str):
            last_reset = datetime.fromisoformat(last_reset.replace("Z", "+00:00"))

        # Simple check: if current month > last reset month, reset
        if now.month != last_reset.month or now.year != last_reset.year:
            await crud_tenant_quotas.update(
                db=self.db, object={"current_usage": 0, "last_reset": now}, id=quota["id"]
            )
