"""CRUD operations for billing system."""

from fastcrud import FastCRUD

from ..models import BillingPlan, Tenant, TenantBillingConfig, TenantQuota, TenantSubscription, UsageRecord
from ..schemas import (
    BillingPlanCreate,
    BillingPlanRead,
    BillingPlanUpdate,
    TenantBillingConfigCreate,
    TenantBillingConfigRead,
    TenantBillingConfigUpdate,
    TenantCreate,
    TenantQuotaCreate,
    TenantQuotaRead,
    TenantQuotaUpdate,
    TenantRead,
    TenantSubscriptionCreate,
    TenantSubscriptionRead,
    TenantSubscriptionUpdate,
    TenantUpdate,
    UsageRecordCreate,
    UsageRecordRead,
    UsageRecordUpdate,
)

# Tenant CRUD
CRUDTenant = FastCRUD[Tenant, TenantCreate, TenantUpdate, TenantUpdate, TenantUpdate, TenantRead]
crud_tenants = CRUDTenant(Tenant)

# Billing Plan CRUD
CRUDBillingPlan = FastCRUD[
    BillingPlan, BillingPlanCreate, BillingPlanUpdate, BillingPlanUpdate, BillingPlanUpdate, BillingPlanRead
]
crud_billing_plans = CRUDBillingPlan(BillingPlan)

# Tenant Billing Config CRUD
CRUDTenantBillingConfig = FastCRUD[
    TenantBillingConfig,
    TenantBillingConfigCreate,
    TenantBillingConfigUpdate,
    TenantBillingConfigUpdate,
    TenantBillingConfigUpdate,
    TenantBillingConfigRead,
]
crud_tenant_billing_configs = CRUDTenantBillingConfig(TenantBillingConfig)

# Tenant Subscription CRUD
CRUDTenantSubscription = FastCRUD[
    TenantSubscription,
    TenantSubscriptionCreate,
    TenantSubscriptionUpdate,
    TenantSubscriptionUpdate,
    TenantSubscriptionUpdate,
    TenantSubscriptionRead,
]
crud_tenant_subscriptions = CRUDTenantSubscription(TenantSubscription)

# Usage Record CRUD
CRUDUsageRecord = FastCRUD[
    UsageRecord, UsageRecordCreate, UsageRecordUpdate, UsageRecordUpdate, UsageRecordUpdate, UsageRecordRead
]
crud_usage_records = CRUDUsageRecord(UsageRecord)

# Tenant Quota CRUD
CRUDTenantQuota = FastCRUD[
    TenantQuota, TenantQuotaCreate, TenantQuotaUpdate, TenantQuotaUpdate, TenantQuotaUpdate, TenantQuotaRead
]
crud_tenant_quotas = CRUDTenantQuota(TenantQuota)

__all__ = [
    "crud_tenants",
    "crud_billing_plans",
    "crud_tenant_billing_configs",
    "crud_tenant_subscriptions",
    "crud_usage_records",
    "crud_tenant_quotas",
]
