"""Add billing system tables

Revision ID: 001_billing_system
Revises:
Create Date: 2025-11-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "001_billing_system"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create tenant table
    op.create_table(
        "tenant",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=50), nullable=False),
        sa.Column("owner_user_id", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.ForeignKeyConstraint(["owner_user_id"], ["user.id"], name=op.f("fk_tenant_owner_user_id_user")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant")),
        sa.UniqueConstraint("uuid", name=op.f("uq_tenant_uuid")),
        sa.UniqueConstraint("slug", name=op.f("uq_tenant_slug")),
    )
    op.create_index(op.f("ix_tenant_owner_user_id"), "tenant", ["owner_user_id"], unique=False)
    op.create_index(op.f("ix_tenant_slug"), "tenant", ["slug"], unique=True)
    op.create_index(op.f("ix_tenant_is_deleted"), "tenant", ["is_deleted"], unique=False)

    # Create billing_plan table
    op.create_table(
        "billing_plan",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column(
            "billing_type",
            sa.Enum("SUBSCRIPTION", "USAGE_BASED", "HYBRID", name="billingtype"),
            nullable=False,
        ),
        sa.Column("price_monthly", sa.Float(), nullable=True),
        sa.Column("price_yearly", sa.Float(), nullable=True),
        sa.Column(
            "unit_type",
            sa.Enum("SURVEY", "GENERATION", "API_CALL", "QUESTION", "ANSWER", "CREDIT", name="usageunit"),
            nullable=True,
        ),
        sa.Column("price_per_unit", sa.Float(), nullable=True),
        sa.Column("features", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'")),
        sa.Column(
            "provider_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'")
        ),
        sa.Column(
            "currencies",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[\"USD\"]'"),
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_billing_plan")),
        sa.UniqueConstraint("uuid", name=op.f("uq_billing_plan_uuid")),
    )
    op.create_index(op.f("ix_billing_plan_is_deleted"), "billing_plan", ["is_deleted"], unique=False)

    # Create tenant_billing_config table
    op.create_table(
        "tenant_billing_config",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column(
            "billing_type",
            sa.Enum("SUBSCRIPTION", "USAGE_BASED", "HYBRID", name="billingtype"),
            nullable=False,
        ),
        sa.Column(
            "payment_provider",
            sa.Enum("STRIPE", "MERCADOPAGO", name="paymentprovider"),
            nullable=False,
            server_default=sa.text("'STRIPE'"),
        ),
        sa.Column(
            "provider_config", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'")
        ),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default=sa.text("'USD'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], name=op.f("fk_tenant_billing_config_tenant_id_tenant")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_billing_config")),
        sa.UniqueConstraint("uuid", name=op.f("uq_tenant_billing_config_uuid")),
        sa.UniqueConstraint("tenant_id", name=op.f("uq_tenant_billing_config_tenant_id")),
    )
    op.create_index(op.f("ix_tenant_billing_config_tenant_id"), "tenant_billing_config", ["tenant_id"], unique=True)

    # Create tenant_subscription table
    op.create_table(
        "tenant_subscription",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "ACTIVE",
                "CANCELED",
                "PAST_DUE",
                "TRIALING",
                "INCOMPLETE",
                "INCOMPLETE_EXPIRED",
                "UNPAID",
                name="subscriptionstatus",
            ),
            nullable=False,
            server_default=sa.text("'ACTIVE'"),
        ),
        sa.Column(
            "interval",
            sa.Enum("MONTH", "YEAR", name="billinginterval"),
            nullable=False,
            server_default=sa.text("'MONTH'"),
        ),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("provider_subscription_id", sa.String(length=200), nullable=False),
        sa.Column("provider_customer_id", sa.String(length=200), nullable=False),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("canceled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["plan_id"], ["billing_plan.id"], name=op.f("fk_tenant_subscription_plan_id_billing_plan")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], name=op.f("fk_tenant_subscription_tenant_id_tenant")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_subscription")),
        sa.UniqueConstraint("uuid", name=op.f("uq_tenant_subscription_uuid")),
        sa.UniqueConstraint("provider_subscription_id", name=op.f("uq_tenant_subscription_provider_subscription_id")),
    )
    op.create_index(op.f("ix_tenant_subscription_tenant_id"), "tenant_subscription", ["tenant_id"], unique=False)
    op.create_index(
        op.f("ix_tenant_subscription_provider_subscription_id"),
        "tenant_subscription",
        ["provider_subscription_id"],
        unique=True,
    )

    # Create usage_record table
    op.create_table(
        "usage_record",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column(
            "unit_type",
            sa.Enum("SURVEY", "GENERATION", "API_CALL", "QUESTION", "ANSWER", "CREDIT", name="usageunit"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("unit_price", sa.Float(), nullable=False),
        sa.Column("total_amount", sa.Float(), nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("is_charged", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("charged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider_invoice_id", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], name=op.f("fk_usage_record_tenant_id_tenant")),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], name=op.f("fk_usage_record_user_id_user")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_usage_record")),
        sa.UniqueConstraint("uuid", name=op.f("uq_usage_record_uuid")),
    )
    op.create_index(op.f("ix_usage_record_tenant_id"), "usage_record", ["tenant_id"], unique=False)

    # Create tenant_quota table
    op.create_table(
        "tenant_quota",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("prepaid_credits", sa.Float(), nullable=False, server_default=sa.text("0.0")),
        sa.Column("monthly_limit", sa.Integer(), nullable=True),
        sa.Column("current_usage", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("last_reset", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], name=op.f("fk_tenant_quota_tenant_id_tenant")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_quota")),
        sa.UniqueConstraint("uuid", name=op.f("uq_tenant_quota_uuid")),
        sa.UniqueConstraint("tenant_id", name=op.f("uq_tenant_quota_tenant_id")),
    )
    op.create_index(op.f("ix_tenant_quota_tenant_id"), "tenant_quota", ["tenant_id"], unique=True)


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_index(op.f("ix_tenant_quota_tenant_id"), table_name="tenant_quota")
    op.drop_table("tenant_quota")

    op.drop_index(op.f("ix_usage_record_tenant_id"), table_name="usage_record")
    op.drop_table("usage_record")

    op.drop_index(op.f("ix_tenant_subscription_provider_subscription_id"), table_name="tenant_subscription")
    op.drop_index(op.f("ix_tenant_subscription_tenant_id"), table_name="tenant_subscription")
    op.drop_table("tenant_subscription")

    op.drop_index(op.f("ix_tenant_billing_config_tenant_id"), table_name="tenant_billing_config")
    op.drop_table("tenant_billing_config")

    op.drop_index(op.f("ix_billing_plan_is_deleted"), table_name="billing_plan")
    op.drop_table("billing_plan")

    op.drop_index(op.f("ix_tenant_is_deleted"), table_name="tenant")
    op.drop_index(op.f("ix_tenant_slug"), table_name="tenant")
    op.drop_index(op.f("ix_tenant_owner_user_id"), table_name="tenant")
    op.drop_table("tenant")

    # Drop enums
    sa.Enum(name="billinginterval").drop(op.get_bind())
    sa.Enum(name="subscriptionstatus").drop(op.get_bind())
    sa.Enum(name="paymentprovider").drop(op.get_bind())
    sa.Enum(name="usageunit").drop(op.get_bind())
    sa.Enum(name="billingtype").drop(op.get_bind())
