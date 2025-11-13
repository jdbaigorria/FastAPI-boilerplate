"""Billing API router."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.exceptions import HTTPException
from fastcrud import PaginatedListResponse, compute_offset, paginated_response
from sqlalchemy.ext.asyncio import AsyncSession

from ...api.dependencies import get_current_user
from ...core.db.database import async_get_db
from .crud import crud_billing_plans, crud_tenant_billing_configs, crud_tenants
from .dependencies import get_billing_service, get_payment_provider, get_tenant_from_header, verify_tenant_exists
from .enums import BillingType, PaymentProvider
from .schemas import (
    BillingPlanCreate,
    BillingPlanRead,
    BillingPlanUpdate,
    BillingStatusResponse,
    CanUseResourceRequest,
    CanUseResourceResponse,
    CheckoutRequest,
    CheckoutResponse,
    RecordUsageRequest,
    RecordUsageResponse,
    TenantBillingConfigCreate,
    TenantBillingConfigRead,
    TenantCreate,
    TenantRead,
)
from .services import StripeProvider, SubscriptionBillingService

router = APIRouter(prefix="/billing", tags=["billing"])


# ============================================================================
# Tenant Management Endpoints
# ============================================================================


@router.post("/tenants", response_model=TenantRead, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    request: Request,
    tenant: TenantCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
) -> dict[str, Any]:
    """
    Create a new tenant/organization.

    Requires authentication.
    """
    # Check if slug already exists
    existing = await crud_tenants.exists(db=db, slug=tenant.slug)
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tenant slug already exists")

    # Create tenant
    created_tenant = await crud_tenants.create(db=db, object=tenant)
    return await crud_tenants.get(db=db, id=created_tenant["id"])


@router.get("/tenants/{tenant_id}", response_model=TenantRead)
async def get_tenant(
    request: Request,
    tenant_id: int,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
) -> dict[str, Any]:
    """Get tenant details."""
    tenant = await crud_tenants.get(db=db, id=tenant_id, is_deleted=False)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")

    return tenant


# ============================================================================
# Billing Plan Management Endpoints (Admin)
# ============================================================================


@router.post("/plans", response_model=BillingPlanRead, status_code=status.HTTP_201_CREATED)
async def create_billing_plan(
    request: Request,
    plan: BillingPlanCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
) -> dict[str, Any]:
    """
    Create a new billing plan.

    Requires admin/superuser authentication.
    """
    # TODO: Add superuser check
    created_plan = await crud_billing_plans.create(db=db, object=plan)
    return await crud_billing_plans.get(db=db, id=created_plan["id"])


@router.get("/plans", response_model=PaginatedListResponse[BillingPlanRead])
async def list_billing_plans(
    request: Request,
    db: Annotated[AsyncSession, Depends(async_get_db)],
    page: int = 1,
    items_per_page: int = 10,
) -> dict:
    """List all active billing plans."""
    plans_data = await crud_billing_plans.get_multi(
        db=db, offset=compute_offset(page, items_per_page), limit=items_per_page, is_deleted=False, is_active=True
    )

    return paginated_response(crud_data=plans_data, page=page, items_per_page=items_per_page)


@router.get("/plans/{plan_id}", response_model=BillingPlanRead)
async def get_billing_plan(
    request: Request,
    plan_id: int,
    db: Annotated[AsyncSession, Depends(async_get_db)],
) -> dict[str, Any]:
    """Get billing plan details."""
    plan = await crud_billing_plans.get(db=db, id=plan_id, is_deleted=False)
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Billing plan not found")

    return plan


@router.patch("/plans/{plan_id}", response_model=BillingPlanRead)
async def update_billing_plan(
    request: Request,
    plan_id: int,
    plan_update: BillingPlanUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
) -> dict[str, Any]:
    """Update a billing plan."""
    # TODO: Add superuser check
    await crud_billing_plans.update(db=db, object=plan_update, id=plan_id)
    return await crud_billing_plans.get(db=db, id=plan_id)


# ============================================================================
# Tenant Billing Configuration
# ============================================================================


@router.post("/config", response_model=TenantBillingConfigRead, status_code=status.HTTP_201_CREATED)
async def create_billing_config(
    request: Request,
    config: TenantBillingConfigCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
) -> dict[str, Any]:
    """Create billing configuration for a tenant."""
    # Check if config already exists
    existing = await crud_tenant_billing_configs.get(db=db, tenant_id=config.tenant_id)
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Billing configuration already exists")

    created_config = await crud_tenant_billing_configs.create(db=db, object=config)
    return await crud_tenant_billing_configs.get(db=db, id=created_config["id"])


@router.get("/config", response_model=TenantBillingConfigRead)
async def get_billing_config(
    request: Request,
    tenant_id: Annotated[int, Depends(get_tenant_from_header)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
) -> dict[str, Any]:
    """Get billing configuration for the current tenant."""
    config = await crud_tenant_billing_configs.get(db=db, tenant_id=tenant_id)
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Billing configuration not found")

    return config


# ============================================================================
# Checkout & Subscription Management
# ============================================================================


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout_session(
    request: Request,
    checkout_request: CheckoutRequest,
    tenant_id: Annotated[int, Depends(get_tenant_from_header)],
    tenant: Annotated[dict, Depends(verify_tenant_exists)],
    billing_service: Annotated[SubscriptionBillingService, Depends(get_billing_service)],
) -> dict[str, Any]:
    """
    Create a checkout session for subscription payment.

    Requires X-Tenant-ID header.
    """
    try:
        checkout_data = await billing_service.create_checkout_session(
            tenant_id=tenant_id,
            plan_id=checkout_request.plan_id,
            success_url=checkout_request.success_url,
            cancel_url=checkout_request.cancel_url,
            interval=checkout_request.interval,
        )

        return checkout_data
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/status", response_model=BillingStatusResponse)
async def get_billing_status(
    request: Request,
    tenant_id: Annotated[int, Depends(get_tenant_from_header)],
    tenant: Annotated[dict, Depends(verify_tenant_exists)],
    billing_service: Annotated[SubscriptionBillingService, Depends(get_billing_service)],
) -> dict[str, Any]:
    """
    Get current billing status for the tenant.

    Includes subscription, quota, and plan details.
    Requires X-Tenant-ID header.
    """
    status_data = await billing_service.get_billing_status(tenant_id=tenant_id)
    return status_data


@router.post("/cancel")
async def cancel_subscription(
    request: Request,
    immediately: bool = False,
    tenant_id: Annotated[int, Depends(get_tenant_from_header)],
    tenant: Annotated[dict, Depends(verify_tenant_exists)],
    billing_service: Annotated[SubscriptionBillingService, Depends(get_billing_service)],
) -> dict[str, Any]:
    """
    Cancel the current subscription.

    Args:
        immediately: If True, cancel immediately; otherwise at period end

    Requires X-Tenant-ID header.
    """
    try:
        result = await billing_service.cancel_subscription(tenant_id=tenant_id, immediately=immediately)
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ============================================================================
# Usage Tracking
# ============================================================================


@router.post("/can-use", response_model=CanUseResourceResponse)
async def check_can_use_resource(
    request: Request,
    can_use_request: CanUseResourceRequest,
    tenant_id: Annotated[int, Depends(get_tenant_from_header)],
    tenant: Annotated[dict, Depends(verify_tenant_exists)],
    billing_service: Annotated[SubscriptionBillingService, Depends(get_billing_service)],
) -> dict[str, Any]:
    """
    Check if tenant can use a resource.

    Verifies quota/credits availability.
    Requires X-Tenant-ID header.
    """
    can_use = await billing_service.can_use_resource(
        tenant_id=tenant_id, unit_type=can_use_request.unit_type.value, quantity=can_use_request.quantity
    )

    return can_use


@router.post("/use", response_model=RecordUsageResponse)
async def record_usage(
    request: Request,
    usage_request: RecordUsageRequest,
    tenant_id: Annotated[int, Depends(get_tenant_from_header)],
    tenant: Annotated[dict, Depends(verify_tenant_exists)],
    current_user: Annotated[dict, Depends(get_current_user)],
    billing_service: Annotated[SubscriptionBillingService, Depends(get_billing_service)],
) -> dict[str, Any]:
    """
    Record resource usage.

    Decrements quota/credits and creates usage record.
    Requires X-Tenant-ID header and authentication.
    """
    try:
        result = await billing_service.record_usage(
            tenant_id=tenant_id,
            user_id=current_user["id"],
            unit_type=usage_request.unit_type.value,
            quantity=usage_request.quantity,
            resource_id=usage_request.resource_id,
            metadata=usage_request.metadata,
        )

        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ============================================================================
# Webhooks
# ============================================================================


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: Annotated[str, Header(alias="stripe-signature")],
    db: Annotated[AsyncSession, Depends(async_get_db)],
) -> dict[str, Any]:
    """
    Handle Stripe webhooks.

    Processes subscription events (created, updated, canceled).
    """
    # Get raw body
    payload = await request.body()

    # Get payment provider (without tenant context for webhooks)
    from ...core.config import settings

    payment_provider = StripeProvider(api_key=settings.STRIPE_SECRET_KEY, webhook_secret=settings.STRIPE_WEBHOOK_SECRET)

    try:
        # Verify webhook signature
        event = await payment_provider.verify_webhook(payload=payload, signature=stripe_signature)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Webhook verification failed: {str(e)}")

    # Process event based on metadata (extract tenant info)
    event_type = event["event_type"]

    # For subscription events, we need to get the billing service
    # Extract tenant_id from metadata if available
    metadata = event.get("data", {}).get("metadata", {})

    if not metadata.get("tenant_id"):
        # For events without tenant metadata, try to look up by subscription ID
        if event_type.startswith("customer.subscription"):
            from .crud import crud_tenant_billing_configs, crud_tenant_subscriptions

            subscription_id = event["data"].get("id")
            if subscription_id:
                subscription = await crud_tenant_subscriptions.get(
                    db=db, provider_subscription_id=subscription_id
                )
                if subscription:
                    tenant_id = subscription["tenant_id"]
                    metadata["tenant_id"] = str(tenant_id)

    if metadata.get("tenant_id"):
        tenant_id = int(metadata["tenant_id"])

        # Get billing config to determine billing type
        config = await crud_tenant_billing_configs.get(db=db, tenant_id=tenant_id)
        if config and config["billing_type"] == BillingType.SUBSCRIPTION:
            billing_service = SubscriptionBillingService(db=db, payment_provider=payment_provider)

            try:
                result = await billing_service.handle_webhook_event(event)
                return result
            except Exception as e:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error processing webhook: {str(e)}"
                )

    # If we can't process the event, just acknowledge it
    return {"status": "received", "event_type": event_type}
