"""
Tenant Repository

CRUD operations for the Tenant model.
"""

import uuid as uuid_pkg

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Tenant
from .schemas import TenantCreate, TenantUpdate


class TenantRepository:
    """
    Repository for Tenant CRUD operations.

    Provides async methods for creating, reading, updating, and deleting tenants.

    Usage:
        ```python
        from app.extensions.multi_tenancy.repository import tenant_repository

        async def create_new_tenant(db: AsyncSession):
            tenant_data = TenantCreate(
                name="Acme Corp",
                slug="acme-corp"
            )
            tenant = await tenant_repository.create(db, tenant_data)
            return tenant
        ```
    """

    async def create(self, db: AsyncSession, tenant_data: TenantCreate) -> Tenant:
        """
        Create a new tenant.

        Args:
            db: Database session
            tenant_data: Tenant data to create

        Returns:
            The created Tenant instance

        Example:
            ```python
            tenant = await tenant_repository.create(
                db,
                TenantCreate(name="Acme Corp", slug="acme-corp")
            )
            ```
        """
        db_tenant = Tenant(**tenant_data.model_dump())
        db.add(db_tenant)
        await db.commit()
        await db.refresh(db_tenant)
        return db_tenant

    async def get_by_id(
        self, db: AsyncSession, tenant_id: uuid_pkg.UUID
    ) -> Tenant | None:
        """
        Get a tenant by its ID.

        Args:
            db: Database session
            tenant_id: UUID of the tenant

        Returns:
            Tenant instance if found, None otherwise

        Example:
            ```python
            tenant = await tenant_repository.get_by_id(
                db,
                UUID("123e4567-e89b-12d3-a456-426614174000")
            )
            ```
        """
        result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
        return result.scalar_one_or_none()

    async def get_by_slug(self, db: AsyncSession, slug: str) -> Tenant | None:
        """
        Get a tenant by its slug.

        Args:
            db: Database session
            slug: The tenant's slug (e.g., "acme-corp")

        Returns:
            Tenant instance if found, None otherwise

        Example:
            ```python
            tenant = await tenant_repository.get_by_slug(db, "acme-corp")
            ```
        """
        result = await db.execute(select(Tenant).where(Tenant.slug == slug))
        return result.scalar_one_or_none()

    async def get_all(
        self, db: AsyncSession, skip: int = 0, limit: int = 100
    ) -> list[Tenant]:
        """
        Get all tenants with pagination.

        Args:
            db: Database session
            skip: Number of records to skip (default: 0)
            limit: Maximum number of records to return (default: 100)

        Returns:
            List of Tenant instances

        Example:
            ```python
            # Get first 10 tenants
            tenants = await tenant_repository.get_all(db, skip=0, limit=10)
            ```
        """
        result = await db.execute(select(Tenant).offset(skip).limit(limit))
        return list(result.scalars().all())

    async def get_active(
        self, db: AsyncSession, skip: int = 0, limit: int = 100
    ) -> list[Tenant]:
        """
        Get all active tenants with pagination.

        Args:
            db: Database session
            skip: Number of records to skip (default: 0)
            limit: Maximum number of records to return (default: 100)

        Returns:
            List of active Tenant instances

        Example:
            ```python
            active_tenants = await tenant_repository.get_active(db)
            ```
        """
        result = await db.execute(
            select(Tenant).where(Tenant.is_active == True).offset(skip).limit(limit)
        )
        return list(result.scalars().all())

    async def update(
        self,
        db: AsyncSession,
        tenant_id: uuid_pkg.UUID,
        tenant_update: TenantUpdate,
    ) -> Tenant | None:
        """
        Update a tenant.

        Args:
            db: Database session
            tenant_id: UUID of the tenant to update
            tenant_update: Fields to update

        Returns:
            Updated Tenant instance if found, None otherwise

        Example:
            ```python
            updated_tenant = await tenant_repository.update(
                db,
                tenant_id,
                TenantUpdate(name="New Name", is_active=False)
            )
            ```
        """
        tenant = await self.get_by_id(db, tenant_id)
        if not tenant:
            return None

        # Update only provided fields
        update_data = tenant_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(tenant, field, value)

        await db.commit()
        await db.refresh(tenant)
        return tenant

    async def delete(self, db: AsyncSession, tenant_id: uuid_pkg.UUID) -> bool:
        """
        Delete a tenant (hard delete).

        Args:
            db: Database session
            tenant_id: UUID of the tenant to delete

        Returns:
            True if deleted, False if not found

        Note:
            This is a hard delete. Consider using soft delete (is_active=False) instead.

        Example:
            ```python
            deleted = await tenant_repository.delete(db, tenant_id)
            if deleted:
                print("Tenant deleted successfully")
            ```
        """
        tenant = await self.get_by_id(db, tenant_id)
        if not tenant:
            return False

        await db.delete(tenant)
        await db.commit()
        return True

    async def deactivate(self, db: AsyncSession, tenant_id: uuid_pkg.UUID) -> bool:
        """
        Deactivate a tenant (soft delete).

        This is preferred over hard delete to maintain data integrity.

        Args:
            db: Database session
            tenant_id: UUID of the tenant to deactivate

        Returns:
            True if deactivated, False if not found

        Example:
            ```python
            deactivated = await tenant_repository.deactivate(db, tenant_id)
            ```
        """
        tenant = await self.get_by_id(db, tenant_id)
        if not tenant:
            return False

        tenant.is_active = False
        await db.commit()
        return True


# Singleton instance for easy import
tenant_repository = TenantRepository()
