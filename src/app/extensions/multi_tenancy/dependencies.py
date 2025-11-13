"""
Multi-tenancy Dependencies

FastAPI dependencies for accessing tenant context in endpoints.
"""

import uuid as uuid_pkg

from fastapi import HTTPException, Request


def get_current_tenant_id(request: Request) -> uuid_pkg.UUID:
    """
    FastAPI dependency to get the current tenant ID from the request.

    This dependency extracts the tenant_id that was injected by TenantMiddleware
    into request.state. Use this in any endpoint that needs tenant context.

    Usage:
        ```python
        from uuid import UUID
        from fastapi import APIRouter, Depends
        from app.extensions.multi_tenancy.dependencies import get_current_tenant_id

        router = APIRouter()

        @router.get("/items")
        async def get_items(
            tenant_id: UUID = Depends(get_current_tenant_id),
            db: AsyncSession = Depends(async_get_db)
        ):
            # Query items for this tenant only
            result = await db.execute(
                select(Item).where(Item.tenant_id == tenant_id)
            )
            return result.scalars().all()
        ```

    Args:
        request: The FastAPI request object (injected automatically)

    Returns:
        UUID of the current tenant

    Raises:
        HTTPException(400): If tenant_id is not found in request.state
                           (usually means TenantMiddleware is not enabled)
    """
    tenant_id = getattr(request.state, "tenant_id", None)

    if not tenant_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "Tenant ID not found in request context. "
                "Ensure TenantMiddleware is enabled in your application."
            ),
        )

    return tenant_id
