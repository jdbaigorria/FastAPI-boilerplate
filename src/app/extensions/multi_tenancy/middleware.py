"""
Tenant Middleware

Extracts tenant_id from X-Tenant-ID header and injects it into request.state.
This makes the tenant_id available to all endpoints via the get_current_tenant_id dependency.
"""

import logging
import uuid as uuid_pkg

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware for multi-tenancy support via X-Tenant-ID header.

    This middleware:
    1. Extracts tenant_id from the X-Tenant-ID header
    2. Validates it's a valid UUID
    3. Injects it into request.state.tenant_id
    4. Allows public routes to bypass tenant requirement

    Public routes (no X-Tenant-ID required):
    - /docs, /redoc, /openapi.json (API documentation)
    - /health (health check endpoint)
    - /api/v1/auth/* (authentication endpoints)

    For all other routes, X-Tenant-ID header is REQUIRED.

    Usage in main_extended.py:
        ```python
        from app.extensions.multi_tenancy.middleware import TenantMiddleware

        app = FastAPI()
        app.add_middleware(TenantMiddleware)
        ```

    Making requests with tenant:
        ```bash
        curl -H "X-Tenant-ID: 123e4567-e89b-12d3-a456-426614174000" \\
             http://localhost:8000/api/v1/items
        ```

    Raises:
        HTTPException(400): If X-Tenant-ID header is missing on protected routes
        HTTPException(400): If X-Tenant-ID header is not a valid UUID
    """

    # Routes that don't require tenant context
    PUBLIC_PATHS = [
        "/docs",
        "/redoc",
        "/openapi.json",
        "/health",
    ]

    # Path prefixes that don't require tenant context
    PUBLIC_PREFIXES = [
        "/api/v1/auth",
    ]

    async def dispatch(self, request: Request, call_next):
        """
        Process each request to extract and validate tenant_id.

        Args:
            request: The incoming HTTP request
            call_next: The next middleware or route handler

        Returns:
            Response from the next handler

        Raises:
            HTTPException: If tenant_id is missing or invalid for protected routes
        """
        path = request.url.path

        # Check if this is a public route
        is_public = self._is_public_path(path)

        if is_public:
            # Public routes don't need tenant_id
            return await call_next(request)

        # Extract tenant_id from header
        tenant_id_str = request.headers.get("X-Tenant-ID")

        if not tenant_id_str:
            logger.warning(f"Missing X-Tenant-ID header for protected path: {path}")
            raise HTTPException(
                status_code=400,
                detail="X-Tenant-ID header is required for this endpoint",
            )

        # Validate UUID format
        try:
            tenant_uuid = uuid_pkg.UUID(tenant_id_str)
        except ValueError:
            logger.warning(f"Invalid tenant ID format received: {tenant_id_str}")
            raise HTTPException(
                status_code=400,
                detail="Invalid X-Tenant-ID format. Must be a valid UUID.",
            )

        # Inject tenant_id into request state
        request.state.tenant_id = tenant_uuid

        # Continue to next middleware/handler
        response = await call_next(request)
        return response

    def _is_public_path(self, path: str) -> bool:
        """
        Check if a path is public (doesn't require tenant context).

        Args:
            path: The request path to check

        Returns:
            True if the path is public, False otherwise
        """
        # Check exact matches
        if path in self.PUBLIC_PATHS:
            return True

        # Check prefix matches
        for prefix in self.PUBLIC_PREFIXES:
            if path.startswith(prefix):
                return True

        return False
