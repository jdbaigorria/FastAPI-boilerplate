"""Dependencies for billing endpoints."""

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.config import settings
from ...core.db.database import async_get_db
from .crud import crud_tenant_billing_configs, crud_tenants
from .enums import BillingType
from .services import StripeProvider, SubscriptionBillingService


async def get_tenant_from_header(
    x_tenant_id: Annotated[int | None, Header()] = None,
) -> int:
    """
    Get tenant ID from request header.

    In a real application, you might extract this from:
    - JWT token claims
    - Subdomain
    - Custom header
    - Request path parameter

    Args:
        x_tenant_id: Tenant ID from X-Tenant-ID header

    Returns:
        Tenant ID

    Raises:
        HTTPException: If tenant ID is not provided
    """
    if x_tenant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="X-Tenant-ID header is required")

    return x_tenant_id


async def get_payment_provider(
    tenant_id: Annotated[int, Depends(get_tenant_from_header)], db: Annotated[AsyncSession, Depends(async_get_db)]
):
    """
    Get payment provider instance for the tenant.

    Args:
        tenant_id: Tenant ID
        db: Database session

    Returns:
        Payment provider instance

    Raises:
        HTTPException: If billing config not found or provider not supported
    """
    # Get tenant billing config
    config = await crud_tenant_billing_configs.get(db=db, tenant_id=tenant_id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Billing configuration not found for tenant {tenant_id}"
        )

    provider_type = config["payment_provider"]

    if provider_type == "stripe":
        # Get Stripe credentials from settings
        api_key = settings.STRIPE_SECRET_KEY
        webhook_secret = settings.STRIPE_WEBHOOK_SECRET

        return StripeProvider(api_key=api_key, webhook_secret=webhook_secret)

    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported payment provider: {provider_type}")


async def get_billing_service(
    tenant_id: Annotated[int, Depends(get_tenant_from_header)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
    payment_provider: Annotated[StripeProvider, Depends(get_payment_provider)],
):
    """
    Get billing service instance for the tenant.

    Args:
        tenant_id: Tenant ID
        db: Database session
        payment_provider: Payment provider instance

    Returns:
        Billing service instance

    Raises:
        HTTPException: If billing config not found or billing type not supported
    """
    # Get tenant billing config
    config = await crud_tenant_billing_configs.get(db=db, tenant_id=tenant_id)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Billing configuration not found for tenant {tenant_id}"
        )

    billing_type = config["billing_type"]

    if billing_type == BillingType.SUBSCRIPTION:
        return SubscriptionBillingService(db=db, payment_provider=payment_provider)

    # TODO: Implement UsageBasedBillingService for Phase 2
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported billing type: {billing_type}")


async def verify_tenant_exists(
    tenant_id: Annotated[int, Depends(get_tenant_from_header)], db: Annotated[AsyncSession, Depends(async_get_db)]
) -> dict:
    """
    Verify tenant exists and is active.

    Args:
        tenant_id: Tenant ID
        db: Database session

    Returns:
        Tenant data

    Raises:
        HTTPException: If tenant not found or inactive
    """
    tenant = await crud_tenants.get(db=db, id=tenant_id, is_deleted=False)
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Tenant {tenant_id} not found")

    if not tenant.get("is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Tenant {tenant_id} is inactive")

    return tenant
