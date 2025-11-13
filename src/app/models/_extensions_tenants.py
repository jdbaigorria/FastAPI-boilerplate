"""
Import Tenant model from multi_tenancy extension.

This file ensures that the Tenant model is discovered by Alembic migrations.
It's prefixed with underscore to indicate it's for infrastructure purposes.

DO NOT DELETE: Required for Alembic to detect the tenants table.
"""

# Import the Tenant model so Alembic can detect it
from ..extensions.multi_tenancy.models import Tenant  # noqa: F401

# This import ensures that when Alembic runs migrations,
# the Tenant model is registered in Base.metadata
