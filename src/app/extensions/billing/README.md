# Billing System Extension

A flexible multi-provider billing system for FastAPI applications supporting multiple business models (subscription, pay-per-use, hybrid) and payment providers (Stripe, MercadoPago).

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
  - [Phase 1: Subscription Billing with Stripe](#phase-1-subscription-billing-with-stripe)
  - [Creating Billing Plans](#creating-billing-plans)
  - [Setting up Tenant Billing](#setting-up-tenant-billing)
  - [Checkout Flow](#checkout-flow)
  - [Usage Tracking](#usage-tracking)
  - [Webhook Handling](#webhook-handling)
- [API Reference](#api-reference)
- [Database Schema](#database-schema)
- [Extending](#extending)
- [Testing](#testing)

---

## Features

### Current (Phase 1)
- ✅ **Subscription-based billing** (Netflix-style)
- ✅ **Stripe integration** with Checkout Sessions
- ✅ **Multi-tenant support** with per-tenant configuration
- ✅ **Quota management** with automatic monthly reset
- ✅ **Usage tracking** and history
- ✅ **Webhook handling** for subscription lifecycle events
- ✅ **Flexible plan configuration** with custom features/limits

### Roadmap (Phase 2+)
- 🔜 **Pay-per-use billing** (AWS-style)
- 🔜 **MercadoPago integration**
- 🔜 **Hybrid billing model** (base plan + overage)
- 🔜 **Invoice generation**
- 🔜 **Usage analytics dashboard**

---

## Architecture

```
app/extensions/billing/
├── __init__.py
├── enums.py                          # BillingType, PaymentProvider, UsageUnit, etc.
├── models.py                         # SQLAlchemy models
├── schemas.py                        # Pydantic DTOs
├── router.py                         # API endpoints
├── dependencies.py                   # FastAPI dependencies
├── crud/
│   └── __init__.py                   # FastCRUD instances
├── services/
│   ├── billing/
│   │   ├── base_billing.py           # Abstract billing service
│   │   ├── subscription.py           # Subscription implementation
│   │   └── usage_based.py            # Pay-per-use (Phase 2)
│   └── payment_providers/
│       ├── base_provider.py          # Abstract payment provider
│       ├── stripe_provider.py        # Stripe implementation
│       └── mercadopago_provider.py   # MercadoPago (Phase 2)
└── README.md
```

---

## Installation

### 1. Install Dependencies

Add to your `requirements.txt` or `pyproject.toml`:

```txt
stripe>=7.0.0
```

Install:
```bash
pip install stripe
```

### 2. Run Database Migration

The billing system requires several database tables. Run the migration:

```bash
cd src
alembic upgrade head
```

This creates:
- `tenant` - Organizations/workspaces
- `billing_plan` - Available subscription plans
- `tenant_billing_config` - Per-tenant billing configuration
- `tenant_subscription` - Active subscriptions
- `tenant_quota` - Usage quotas and limits
- `usage_record` - Usage history

### 3. Configure Environment Variables

Add to your `.env` file:

```bash
# Stripe Configuration
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLISHABLE_KEY=pk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
```

**How to get these values:**

1. **Stripe Secret Key**: Dashboard → Developers → API keys → Secret key
2. **Publishable Key**: Dashboard → Developers → API keys → Publishable key
3. **Webhook Secret**: Dashboard → Developers → Webhooks → Add endpoint → Reveal secret

---

## Configuration

### Stripe Setup

#### 1. Create Products and Prices in Stripe

In Stripe Dashboard:

1. Go to **Products** → **Add product**
2. Create a product (e.g., "Pro Plan")
3. Add prices:
   - Monthly: `$29.99/month` → Get price ID (e.g., `price_1ABC...monthly`)
   - Yearly: `$299/year` → Get price ID (e.g., `price_1ABC...yearly`)

#### 2. Set up Webhook Endpoint

1. Go to **Developers** → **Webhooks** → **Add endpoint**
2. Endpoint URL: `https://your-domain.com/api/v1/billing/webhooks/stripe`
3. Events to listen for:
   - `checkout.session.completed`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
4. Copy the **Webhook signing secret** (starts with `whsec_`)

---

## Usage

### Phase 1: Subscription Billing with Stripe

#### Creating Billing Plans

First, create billing plans via API (requires admin/superuser):

```bash
POST /api/v1/billing/plans
Content-Type: application/json

{
  "name": "Pro Plan",
  "description": "Perfect for growing teams",
  "billing_type": "subscription",
  "price_monthly": 29.99,
  "price_yearly": 299.99,
  "features": {
    "monthly_limit": 100,
    "ai_moderation": true,
    "max_users": 5
  },
  "provider_ids": {
    "stripe": {
      "monthly": "price_1ABC...monthly",
      "yearly": "price_1ABC...yearly"
    }
  },
  "currencies": ["USD"]
}
```

Response:
```json
{
  "id": 1,
  "uuid": "550e8400-e29b-41d4-a716-446655440000",
  "name": "Pro Plan",
  "billing_type": "subscription",
  "price_monthly": 29.99,
  "price_yearly": 299.99,
  "is_active": true,
  "created_at": "2025-11-13T10:00:00Z"
}
```

#### Setting up Tenant Billing

1. **Create a Tenant** (organization/workspace):

```bash
POST /api/v1/billing/tenants
Content-Type: application/json
Authorization: Bearer <token>

{
  "name": "Acme Corporation",
  "slug": "acme-corp",
  "owner_user_id": 1
}
```

2. **Create Billing Configuration for Tenant**:

```bash
POST /api/v1/billing/config
Content-Type: application/json
Authorization: Bearer <token>

{
  "tenant_id": 1,
  "billing_type": "subscription",
  "payment_provider": "stripe",
  "currency": "USD"
}
```

#### Checkout Flow

**Frontend Flow:**

1. User clicks "Upgrade to Pro"
2. Frontend calls `/billing/checkout`
3. Backend creates Stripe Checkout Session
4. User is redirected to Stripe payment page
5. After payment, Stripe redirects to success_url
6. Webhook updates subscription in database

**Backend Implementation:**

```bash
POST /api/v1/billing/checkout
Content-Type: application/json
X-Tenant-ID: 1

{
  "plan_id": 1,
  "interval": "month",
  "success_url": "https://your-app.com/billing/success",
  "cancel_url": "https://your-app.com/billing/cancel"
}
```

Response:
```json
{
  "checkout_url": "https://checkout.stripe.com/c/pay/cs_test_...",
  "session_id": "cs_test_..."
}
```

**Redirect user to `checkout_url`**.

#### Usage Tracking

**Pattern: Check → Use → Record**

Before allowing a user to create a resource (e.g., survey):

```python
# In your survey creation endpoint
from app.extensions.billing.dependencies import get_billing_service

@router.post("/surveys")
async def create_survey(
    survey: SurveyCreate,
    tenant_id: Annotated[int, Depends(get_tenant_from_header)],
    current_user: Annotated[dict, Depends(get_current_user)],
    billing_service: Annotated[SubscriptionBillingService, Depends(get_billing_service)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
):
    # 1. Check if tenant can use resource
    can_use = await billing_service.can_use_resource(
        tenant_id=tenant_id,
        unit_type="survey",
        quantity=1
    )

    if not can_use["allowed"]:
        raise HTTPException(
            status_code=403,
            detail=f"Quota exceeded: {can_use['reason']}"
        )

    # 2. Create the resource
    created_survey = await crud_surveys.create(db=db, object=survey)

    # 3. Record usage
    await billing_service.record_usage(
        tenant_id=tenant_id,
        user_id=current_user["id"],
        unit_type="survey",
        quantity=1,
        resource_id=created_survey["uuid"],
        metadata={"survey_name": survey.name}
    )

    return created_survey
```

**Or via direct API calls:**

```bash
# Check quota
POST /api/v1/billing/can-use
X-Tenant-ID: 1

{
  "unit_type": "survey",
  "quantity": 1
}

# Response
{
  "allowed": true,
  "remaining_quota": 99
}

# Record usage
POST /api/v1/billing/use
X-Tenant-ID: 1
Authorization: Bearer <token>

{
  "unit_type": "survey",
  "quantity": 1,
  "resource_id": "550e8400-e29b-41d4-a716-446655440000",
  "metadata": {
    "survey_name": "Customer Feedback Survey"
  }
}

# Response
{
  "success": true,
  "usage_record_id": 123,
  "remaining_quota": 98
}
```

#### Checking Billing Status

```bash
GET /api/v1/billing/status
X-Tenant-ID: 1
```

Response:
```json
{
  "has_active_subscription": true,
  "subscription": {
    "id": 1,
    "plan_id": 1,
    "status": "active",
    "interval": "month",
    "current_period_start": "2025-11-01T00:00:00Z",
    "current_period_end": "2025-12-01T00:00:00Z",
    "cancel_at_period_end": false
  },
  "quota": {
    "monthly_limit": 100,
    "current_usage": 42,
    "prepaid_credits": 0.0,
    "last_reset": "2025-11-01T00:00:00Z"
  },
  "plan": {
    "name": "Pro Plan",
    "billing_type": "subscription",
    "features": {
      "monthly_limit": 100,
      "ai_moderation": true
    }
  }
}
```

#### Canceling Subscription

```bash
POST /api/v1/billing/cancel?immediately=false
X-Tenant-ID: 1
```

- `immediately=false`: Cancel at end of billing period (default)
- `immediately=true`: Cancel immediately

#### Webhook Handling

Webhooks are automatically processed at `/api/v1/billing/webhooks/stripe`.

**Events handled:**

| Event | Action |
|-------|--------|
| `checkout.session.completed` | Create subscription in database, initialize quota |
| `customer.subscription.updated` | Update subscription status, period dates |
| `customer.subscription.deleted` | Mark subscription as canceled |

**Testing Webhooks Locally:**

Use Stripe CLI:

```bash
stripe listen --forward-to localhost:8000/api/v1/billing/webhooks/stripe
stripe trigger checkout.session.completed
```

---

## API Reference

### Tenant Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/billing/tenants` | Create tenant |
| `GET` | `/billing/tenants/{id}` | Get tenant details |

### Billing Plans

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/billing/plans` | Create plan (admin) |
| `GET` | `/billing/plans` | List active plans |
| `GET` | `/billing/plans/{id}` | Get plan details |
| `PATCH` | `/billing/plans/{id}` | Update plan (admin) |

### Billing Configuration

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/billing/config` | Create billing config |
| `GET` | `/billing/config` | Get current config |

### Subscriptions

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/billing/checkout` | Create checkout session |
| `GET` | `/billing/status` | Get billing status |
| `POST` | `/billing/cancel` | Cancel subscription |

### Usage Tracking

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/billing/can-use` | Check if can use resource |
| `POST` | `/billing/use` | Record usage |

### Webhooks

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/billing/webhooks/stripe` | Stripe webhook handler |

---

## Database Schema

### Key Tables

#### `tenant`
Organization/workspace entity.

| Column | Type | Description |
|--------|------|-------------|
| `id` | Integer | Primary key |
| `uuid` | UUID | External UUID |
| `name` | String | Tenant name |
| `slug` | String | URL-friendly identifier |
| `owner_user_id` | Integer | FK to user table |

#### `billing_plan`
Available billing plans.

| Column | Type | Description |
|--------|------|-------------|
| `id` | Integer | Primary key |
| `name` | String | Plan name |
| `billing_type` | Enum | subscription/usage_based/hybrid |
| `price_monthly` | Float | Monthly price |
| `price_yearly` | Float | Yearly price |
| `features` | JSONB | Plan features/limits |
| `provider_ids` | JSONB | Payment provider IDs |

#### `tenant_subscription`
Active subscriptions.

| Column | Type | Description |
|--------|------|-------------|
| `id` | Integer | Primary key |
| `tenant_id` | Integer | FK to tenant |
| `plan_id` | Integer | FK to billing_plan |
| `status` | Enum | active/canceled/past_due/etc. |
| `provider_subscription_id` | String | Stripe subscription ID |
| `current_period_start` | DateTime | Billing period start |
| `current_period_end` | DateTime | Billing period end |

#### `tenant_quota`
Usage quotas and limits.

| Column | Type | Description |
|--------|------|-------------|
| `id` | Integer | Primary key |
| `tenant_id` | Integer | FK to tenant |
| `monthly_limit` | Integer | Monthly usage limit |
| `current_usage` | Integer | Current usage count |
| `prepaid_credits` | Float | Prepaid credits (for usage-based) |
| `last_reset` | DateTime | Last quota reset time |

---

## Extending

### Adding a New Payment Provider (e.g., MercadoPago)

1. **Create provider implementation:**

```python
# app/extensions/billing/services/payment_providers/mercadopago_provider.py

from .base_provider import BasePaymentProvider

class MercadoPagoProvider(BasePaymentProvider):
    async def create_customer(self, email, name, metadata=None):
        # Implement MercadoPago customer creation
        pass

    async def create_checkout_session(self, customer_id, price_id, success_url, cancel_url, metadata=None):
        # Implement MercadoPago checkout
        pass

    # ... implement other methods
```

2. **Update dependencies:**

```python
# app/extensions/billing/dependencies.py

async def get_payment_provider(...):
    if provider_type == "stripe":
        return StripeProvider(...)
    elif provider_type == "mercadopago":
        return MercadoPagoProvider(...)
```

3. **Add webhook handler:**

```python
# app/extensions/billing/router.py

@router.post("/webhooks/mercadopago")
async def mercadopago_webhook(...):
    # Handle MercadoPago webhooks
    pass
```

### Adding Usage-Based Billing (Phase 2)

1. **Implement service:**

```python
# app/extensions/billing/services/billing/usage_based.py

from .base_billing import BaseBillingService

class UsageBasedBillingService(BaseBillingService):
    async def can_use_resource(self, tenant_id, unit_type, quantity=1):
        # Check prepaid credits instead of monthly limit
        quota = await crud_tenant_quotas.get(db=self.db, tenant_id=tenant_id)
        if quota["prepaid_credits"] < (quantity * unit_price):
            return {"allowed": False, "reason": "Insufficient credits"}
        return {"allowed": True, "remaining_quota": quota["prepaid_credits"]}

    async def record_usage(self, tenant_id, user_id, unit_type, quantity=1, **kwargs):
        # Deduct from prepaid credits
        # Create usage record with charge
        pass
```

2. **Update dependencies to use factory:**

```python
async def get_billing_service(...):
    if billing_type == BillingType.SUBSCRIPTION:
        return SubscriptionBillingService(...)
    elif billing_type == BillingType.USAGE_BASED:
        return UsageBasedBillingService(...)
```

---

## Testing

### Manual Testing Checklist

#### 1. Plan Creation
```bash
✅ POST /billing/plans - Create subscription plan
✅ GET /billing/plans - List plans
✅ GET /billing/plans/{id} - Get plan details
```

#### 2. Tenant Setup
```bash
✅ POST /billing/tenants - Create tenant
✅ POST /billing/config - Create billing config
```

#### 3. Subscription Flow
```bash
✅ POST /billing/checkout - Create checkout session
✅ Complete payment in Stripe
✅ Verify webhook creates subscription
✅ GET /billing/status - Verify active subscription
```

#### 4. Usage Tracking
```bash
✅ POST /billing/can-use - Check quota (should allow)
✅ POST /billing/use - Record usage (99 remaining)
✅ Repeat 100 times
✅ POST /billing/can-use - Check quota (should deny)
```

#### 5. Cancellation
```bash
✅ POST /billing/cancel?immediately=false - Cancel at period end
✅ GET /billing/status - Verify cancel_at_period_end=true
```

### Test Stripe Cards

Use these test cards in Stripe Checkout:

| Card Number | Scenario |
|-------------|----------|
| `4242 4242 4242 4242` | Successful payment |
| `4000 0025 0000 3155` | Requires authentication (3D Secure) |
| `4000 0000 0000 9995` | Declined (insufficient funds) |

Expiry: Any future date
CVC: Any 3 digits
ZIP: Any 5 digits

---

## Environment Variables Reference

```bash
# Stripe
STRIPE_SECRET_KEY=sk_test_...              # Required
STRIPE_PUBLISHABLE_KEY=pk_test_...         # Required
STRIPE_WEBHOOK_SECRET=whsec_...            # Required

# PostgreSQL (existing)
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_SERVER=localhost
POSTGRES_PORT=5432
POSTGRES_DB=fastapi_db
```

---

## Troubleshooting

### "Billing configuration not found"
- Ensure you've created a `tenant_billing_config` for the tenant
- Verify `X-Tenant-ID` header is set correctly

### "Plan missing Stripe price ID"
- Check `provider_ids.stripe.monthly` and `.yearly` are set in the plan
- Verify price IDs exist in your Stripe account

### Webhook signature verification fails
- Ensure `STRIPE_WEBHOOK_SECRET` matches the webhook endpoint in Stripe Dashboard
- Use `stripe listen --forward-to` for local testing

### Quota not resetting monthly
- Check `tenant_quota.last_reset` timestamp
- The reset is triggered on first usage check after month change
- For immediate reset, update `last_reset` to previous month

---

## License

Same as parent FastAPI boilerplate project.

---

## Support

For issues and questions:
- Check the [API Reference](#api-reference)
- Review [Testing](#testing) section
- Open an issue in the main repository
