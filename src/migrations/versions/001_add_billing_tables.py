"""add_billing_tables

Revision ID: 001_billing
Revises:
Create Date: 2025-01-13 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001_billing'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enums
    op.execute("""
        CREATE TYPE billing_type AS ENUM ('subscription', 'usage_based');
    """)

    op.execute("""
        CREATE TYPE usage_unit AS ENUM (
            'survey', 'generation', 'api_call', 'storage_gb',
            'user_seat', 'email_sent', 'sms_sent',
            'document_processed', 'video_minute', 'custom'
        );
    """)

    # Create billing_plan table
    op.create_table(
        'billing_plan',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=True),
        sa.Column('billing_type', sa.Enum('SUBSCRIPTION', 'USAGE_BASED', name='billing_type'), nullable=False),
        sa.Column('monthly_price', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('annual_price', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('is_recurring', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('unit_type', sa.Enum(
            'SURVEY', 'GENERATION', 'API_CALL', 'STORAGE_GB',
            'USER_SEAT', 'EMAIL_SENT', 'SMS_SENT',
            'DOCUMENT_PROCESSED', 'VIDEO_MINUTE', 'CUSTOM',
            name='usage_unit'
        ), nullable=True),
        sa.Column('price_per_unit', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('max_usage_limit', sa.Integer(), nullable=True),
        sa.Column('features', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_billing_plan_is_active'), 'billing_plan', ['is_active'])

    # Create tenant_billing_config table
    op.create_table(
        'tenant_billing_config',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', sa.Integer(), nullable=False),
        sa.Column('billing_type', sa.Enum('SUBSCRIPTION', 'USAGE_BASED', name='billing_type'), nullable=False, server_default='usage_based'),
        sa.Column('active_provider', sa.String(length=50), nullable=True),
        sa.Column('provider_config', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('currency', sa.String(length=3), nullable=False, server_default='USD'),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('tenant_id')
    )
    op.create_index(op.f('ix_tenant_billing_config_tenant_id'), 'tenant_billing_config', ['tenant_id'])

    # Create tenant_quota table
    op.create_table(
        'tenant_quota',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', sa.Integer(), nullable=False),
        sa.Column('prepaid_credits', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('current_usage', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('usage_limit', sa.Integer(), nullable=True),
        sa.Column('last_reset', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_tenant_quota_tenant_id'), 'tenant_quota', ['tenant_id'])

    # Create usage_record table
    op.create_table(
        'usage_record',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('tenant_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('unit_type', sa.Enum(
            'SURVEY', 'GENERATION', 'API_CALL', 'STORAGE_GB',
            'USER_SEAT', 'EMAIL_SENT', 'SMS_SENT',
            'DOCUMENT_PROCESSED', 'VIDEO_MINUTE', 'CUSTOM',
            name='usage_unit'
        ), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('unit_price', sa.Float(), nullable=False),
        sa.Column('total_amount', sa.Float(), nullable=False),
        sa.Column('resource_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('is_charged', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('charged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['tenant_id'], ['user.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_usage_record_tenant_id'), 'usage_record', ['tenant_id'])
    op.create_index(op.f('ix_usage_record_user_id'), 'usage_record', ['user_id'])
    op.create_index(op.f('ix_usage_record_unit_type'), 'usage_record', ['unit_type'])
    op.create_index(op.f('ix_usage_record_created_at'), 'usage_record', ['created_at'])


def downgrade() -> None:
    # Drop tables
    op.drop_index(op.f('ix_usage_record_created_at'), table_name='usage_record')
    op.drop_index(op.f('ix_usage_record_unit_type'), table_name='usage_record')
    op.drop_index(op.f('ix_usage_record_user_id'), table_name='usage_record')
    op.drop_index(op.f('ix_usage_record_tenant_id'), table_name='usage_record')
    op.drop_table('usage_record')

    op.drop_index(op.f('ix_tenant_quota_tenant_id'), table_name='tenant_quota')
    op.drop_table('tenant_quota')

    op.drop_index(op.f('ix_tenant_billing_config_tenant_id'), table_name='tenant_billing_config')
    op.drop_table('tenant_billing_config')

    op.drop_index(op.f('ix_billing_plan_is_active'), table_name='billing_plan')
    op.drop_table('billing_plan')

    # Drop enums
    op.execute('DROP TYPE IF EXISTS usage_unit;')
    op.execute('DROP TYPE IF EXISTS billing_type;')
