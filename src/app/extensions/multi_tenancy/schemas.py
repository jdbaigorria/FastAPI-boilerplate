"""
Multi-tenancy Schemas

Pydantic models for Tenant data validation and serialization.
"""

import uuid as uuid_pkg
from datetime import datetime

from pydantic import BaseModel, Field


class TenantBase(BaseModel):
    """Base schema with common tenant fields."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Display name of the tenant/organization",
        examples=["Acme Corporation"],
    )
    slug: str = Field(
        ...,
        min_length=1,
        max_length=100,
        pattern=r"^[a-z0-9-]+$",
        description="URL-friendly unique identifier (lowercase, numbers, hyphens only)",
        examples=["acme-corp"],
    )


class TenantCreate(TenantBase):
    """
    Schema for creating a new tenant.

    Example:
        ```json
        {
            "name": "Acme Corporation",
            "slug": "acme-corp"
        }
        ```
    """

    pass


class TenantUpdate(BaseModel):
    """
    Schema for updating a tenant.

    All fields are optional. Only provided fields will be updated.

    Example:
        ```json
        {
            "name": "Acme Corp Inc.",
            "is_active": false
        }
        ```
    """

    name: str | None = Field(
        None,
        min_length=1,
        max_length=200,
        description="New display name",
    )
    is_active: bool | None = Field(
        None,
        description="Whether the tenant is active",
    )


class TenantResponse(TenantBase):
    """
    Schema for tenant responses.

    This is what the API returns when querying tenants.

    Example:
        ```json
        {
            "id": "123e4567-e89b-12d3-a456-426614174000",
            "name": "Acme Corporation",
            "slug": "acme-corp",
            "is_active": true,
            "created_at": "2024-01-15T10:30:00Z",
            "updated_at": "2024-01-15T10:30:00Z"
        }
        ```
    """

    id: uuid_pkg.UUID = Field(..., description="Unique tenant identifier")
    is_active: bool = Field(..., description="Whether the tenant is active")
    created_at: datetime = Field(..., description="When the tenant was created")
    updated_at: datetime = Field(..., description="When the tenant was last updated")

    class Config:
        """Pydantic configuration."""

        from_attributes = True  # Enable ORM mode for SQLAlchemy models
