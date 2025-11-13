"""
Multi-tenancy Extension for FastAPI Boilerplate

This is an OPTIONAL extension that adds multi-tenancy support to your SaaS application.
It does not modify any core files - only adds new functionality.

Usage:
    1. Apply the Alembic migration to create the tenants table
    2. Add TenantMiddleware to your app in main_extended.py
    3. Use TenantMixin in models that need tenant isolation
    4. Use get_current_tenant_id dependency in endpoints

For detailed documentation, see README.md in this directory.
"""

from .dependencies import get_current_tenant_id
from .middleware import TenantMiddleware
from .models import Tenant, TenantMixin
from .repository import tenant_repository
from .schemas import TenantCreate, TenantResponse, TenantUpdate

__all__ = [
    "Tenant",
    "TenantMixin",
    "TenantMiddleware",
    "get_current_tenant_id",
    "TenantCreate",
    "TenantUpdate",
    "TenantResponse",
    "tenant_repository",
]
