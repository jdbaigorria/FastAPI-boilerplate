"""
Multi-tenancy Models

This module provides:
- Tenant: Model for storing tenant/organization information
- TenantMixin: Reusable mixin to add tenant_id to any model
"""

import uuid as uuid_pkg
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from ...core.db.database import Base


class Tenant(Base):
    """
    Tenant/Organization model for multi-tenancy support.

    Each tenant represents a separate organization or customer in your SaaS.
    Data can be isolated by tenant using the TenantMixin.

    Attributes:
        id: Unique identifier (UUID)
        name: Display name of the tenant/organization
        slug: URL-friendly unique identifier (e.g., 'acme-corp')
        is_active: Whether this tenant is currently active
        created_at: When the tenant was created
        updated_at: When the tenant was last updated
    """

    __tablename__ = "tenants"

    id: Mapped[uuid_pkg.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default_factory=uuid_pkg.uuid4,
        init=False,
    )
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default_factory=lambda: datetime.now(UTC),
        init=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default_factory=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        init=False,
    )


class TenantMixin:
    """
    Mixin to add tenant_id field to any model that needs tenant isolation.

    This mixin is OPTIONAL - only use it on models that need to be isolated by tenant.
    Models without this mixin will work normally and be shared across all tenants.

    Usage:
        ```python
        from app.core.db.database import Base
        from app.extensions.multi_tenancy.models import TenantMixin

        class Question(Base, TenantMixin):
            __tablename__ = "questions"

            id: Mapped[int] = mapped_column(primary_key=True)
            title: Mapped[str] = mapped_column(String(200))
            # tenant_id field is automatically added by TenantMixin
        ```

    When querying, always filter by tenant_id:
        ```python
        questions = await db.execute(
            select(Question).where(Question.tenant_id == current_tenant_id)
        )
        ```
    """

    @declared_attr
    def tenant_id(cls) -> Mapped[uuid_pkg.UUID]:
        """
        UUID of the tenant this record belongs to.

        This field is automatically indexed for query performance.
        It should be set when creating records and used in WHERE clauses when querying.
        """
        return mapped_column(
            UUID(as_uuid=True),
            nullable=False,
            index=True,
            default=None,
        )
