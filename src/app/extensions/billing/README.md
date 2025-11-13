# Billing Extension

A flexible payment processing extension for the FastAPI boilerplate that supports multiple payment providers.

## Overview

This billing extension provides a unified interface for handling subscriptions and one-time payments across different payment providers. Currently supported:

- **Stripe** - Global payment processing
- **MercadoPago** - Latin America payment processing

## Features

- 🔌 **Provider abstraction** - Easy to add new payment providers
- 💳 **Multiple payment methods** - Support for subscriptions and one-time payments
- 🌍 **Multi-currency** - Support for various currencies based on provider
- 🔔 **Webhooks** - Automatic handling of payment provider notifications
- 🏢 **Tenant-based** - Each tenant can use a different payment provider
- 🔒 **Secure** - Webhook verification and secure credential handling

## Table of Contents

- [Installation](#installation)
- [Configuration](#configuration)
  - [Stripe Setup](#stripe-setup)
  - [MercadoPago Setup](#mercadopago-setup)
- [Usage](#usage)
  - [Creating a Customer](#creating-a-customer)
  - [Creating a Subscription](#creating-a-subscription)
  - [Creating a One-Time Payment](#creating-a-one-time-payment)
  - [Cancelling a Subscription](#cancelling-a-subscription)
- [Webhooks](#webhooks)
- [Database Models](#database-models)
- [Adding a New Provider](#adding-a-new-provider)

## Installation

The required dependencies are already included in `pyproject.toml`:

```toml
dependencies = [
    # ... other dependencies
    "stripe>=7.0.0",
    "mercadopago>=2.2.0",
]
```

To install dependencies:

```bash
# Using uv
uv sync

# Or using pip
pip install -e .
```

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and configure your payment provider credentials:

```bash
cp .env.example .env
```

### Stripe Setup

#### 1. Get Credentials

1. Create an account at [https://stripe.com](https://stripe.com)
2. Go to [https://dashboard.stripe.com/apikeys](https://dashboard.stripe.com/apikeys)
3. Copy your **Secret Key** and **Publishable Key**

#### 2. Configure Environment Variables

```bash
# For testing
STRIPE_SECRET_KEY=sk_test_your_stripe_secret_key_here
STRIPE_PUBLIC_KEY=pk_test_your_stripe_public_key_here

# For production
STRIPE_SECRET_KEY=sk_live_your_stripe_secret_key_here
STRIPE_PUBLIC_KEY=pk_live_your_stripe_public_key_here
```

#### 3. Configure Webhooks

1. Go to [https://dashboard.stripe.com/webhooks](https://dashboard.stripe.com/webhooks)
2. Click "Add endpoint"
3. Enter URL: `https://your-domain.com/api/v1/billing/webhooks/stripe`
4. Select events to listen to:
   - `checkout.session.completed`
   - `customer.subscription.created`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
   - `invoice.payment_succeeded`
   - `invoice.payment_failed`
5. Copy the **Signing secret** and add to `.env`:

```bash
STRIPE_WEBHOOK_SECRET=whsec_your_stripe_webhook_secret_here
```

### MercadoPago Setup

#### 1. Get Credentials

1. Create an account at [https://www.mercadopago.com](https://www.mercadopago.com)
2. Go to [https://www.mercadopago.com/developers/panel/app](https://www.mercadopago.com/developers/panel/app)
3. Create a new application
4. Copy your **Access Token** and **Public Key**

#### 2. Configure Environment Variables

```bash
# For testing
MERCADOPAGO_ACCESS_TOKEN=TEST-123456789-your-access-token-here
MERCADOPAGO_PUBLIC_KEY=TEST-your-public-key-here

# For production
MERCADOPAGO_ACCESS_TOKEN=APP_USR-your-production-access-token-here
MERCADOPAGO_PUBLIC_KEY=APP_USR-your-production-public-key-here
```

#### 3. Configure Webhooks

1. In the MercadoPago dashboard, go to "Webhooks"
2. Add new webhook URL: `https://your-domain.com/api/v1/billing/webhooks/mercadopago`
3. Select events:
   - `payment`
   - `subscription_preapproval`

**Note:** MercadoPago uses IPN (Instant Payment Notification) without HMAC signature verification. Instead, the webhook validates by querying the MercadoPago API with the received ID.

#### 4. Supported Currencies

MercadoPago supports various Latin American currencies:

- 🇦🇷 **ARS** - Peso argentino (Argentina)
- 🇲🇽 **MXN** - Peso mexicano (Mexico)
- 🇧🇷 **BRL** - Real brasileño (Brazil)
- 🇨🇱 **CLP** - Peso chileno (Chile)
- 🇨🇴 **COP** - Peso colombiano (Colombia)
- 🇺🇾 **UYU** - Peso uruguayo (Uruguay)

#### 5. Test Cards

For testing MercadoPago payments, use these test cards:

| Card Number         | CVV | Expiry | Result   |
|---------------------|-----|--------|----------|
| 5031 7557 3453 0604 | 123 | 11/25  | Approved |
| 4235 6477 2802 5682 | 123 | 11/25  | Rejected |

Full list: [https://www.mercadopago.com/developers/en/docs/sdks-library/server-side/test-cards](https://www.mercadopago.com/developers/en/docs/sdks-library/server-side/test-cards)

## Usage

### Selecting a Provider for a Tenant

Each tenant (user) can choose their preferred payment provider:

```python
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from app.extensions.billing.models import TenantBillingConfig
from app.extensions.billing.enums import PaymentProvider

async def set_tenant_provider(
    tenant_id: UUID,
    provider: PaymentProvider,
    currency: str,
    db: AsyncSession
):
    """Set payment provider for a tenant"""
    config = TenantBillingConfig(
        tenant_id=tenant_id,
        payment_provider=provider,
        currency=currency
    )
    db.add(config)
    await db.commit()

# Example: Set MercadoPago for a tenant
await set_tenant_provider(
    tenant_id=user.uuid,
    provider=PaymentProvider.MERCADOPAGO,
    currency="ARS",
    db=db
)
```

### Creating a Customer

```python
from app.extensions.billing.services.payment_providers.factory import PaymentProviderFactory

# Get the appropriate provider for the tenant
provider = await PaymentProviderFactory.create(tenant_id=user.uuid, db=db)

# Create customer
customer_id = await provider.create_customer(
    tenant_id=user.uuid,
    email=user.email,
    name=user.name,
    metadata={"tenant_id": str(user.uuid)}
)
```

### Creating a Subscription

```python
# Create subscription checkout session
checkout = await provider.create_subscription_checkout(
    customer_id=customer_id,
    price_id="price_xyz123",  # Stripe price ID or plan name
    plan_name="Premium Plan",
    amount=Decimal("29.99"),
    interval="month",
    success_url="https://your-app.com/success",
    cancel_url="https://your-app.com/cancel",
    metadata={
        "tenant_id": str(user.uuid),
        "currency": "USD"
    }
)

# Redirect user to checkout_url
print(checkout["checkout_url"])  # https://checkout.stripe.com/...
print(checkout["session_id"])    # cs_test_xyz123
print(checkout["provider"])      # "stripe" or "mercadopago"
```

### Creating a One-Time Payment

```python
# Create one-time payment checkout session
checkout = await provider.create_onetime_checkout(
    customer_id=customer_id,
    amount=Decimal("99.99"),
    description="1000 Credits",
    success_url="https://your-app.com/success",
    cancel_url="https://your-app.com/cancel",
    metadata={
        "tenant_id": str(user.uuid),
        "currency": "USD",
        "webhook_url": "https://your-app.com/api/v1/billing/webhooks/mercadopago"
    }
)
```

### Cancelling a Subscription

```python
# Cancel subscription
success = await provider.cancel_subscription(
    subscription_id="sub_xyz123",
    immediate=False  # Cancel at period end (Stripe only)
)

# Note: MercadoPago always cancels immediately
# The immediate parameter is ignored for MercadoPago
```

### Getting Subscription Status

```python
status = await provider.get_subscription_status(
    subscription_id="sub_xyz123"
)

print(status["status"])            # "active", "canceled", etc.
print(status["next_payment_date"]) # Next billing date
print(status["raw_status"])        # Provider-specific status
```

## Webhooks

### Stripe Webhook

Endpoint: `POST /api/v1/billing/webhooks/stripe`

Stripe will send events to this endpoint when payments or subscriptions change. The webhook:

1. Verifies the signature using `STRIPE_WEBHOOK_SECRET`
2. Processes the event based on type
3. Updates database records accordingly

### MercadoPago Webhook (IPN)

Endpoint: `POST /api/v1/billing/webhooks/mercadopago`

MercadoPago sends IPN notifications to this endpoint. The webhook:

1. Receives the notification with an ID
2. Queries MercadoPago API to validate and get full event data
3. Processes the event based on type
4. Updates database records accordingly

**Important:** MercadoPago may send duplicate notifications for the same event. Implement idempotency in your webhook handlers using the payment/subscription ID.

## Database Models

### TenantBillingConfig

Stores billing configuration for each tenant:

```python
class TenantBillingConfig:
    tenant_id: UUID              # Link to user
    payment_provider: str        # "stripe" or "mercadopago"
    provider_customer_id: str    # Customer ID in the provider
    currency: str                # e.g., "USD", "ARS", "MXN"
```

### Subscription

Stores subscription information:

```python
class Subscription:
    tenant_id: UUID                    # Link to user
    payment_provider: str              # "stripe" or "mercadopago"
    provider_subscription_id: str      # Subscription ID in provider
    plan_name: str                     # Plan name
    amount: Decimal                    # Subscription amount
    currency: str                      # Currency code
    interval: str                      # "month" or "year"
    status: str                        # Subscription status
    current_period_start: datetime
    current_period_end: datetime
```

### Payment

Stores one-time payment information:

```python
class Payment:
    tenant_id: UUID               # Link to user
    payment_provider: str         # "stripe" or "mercadopago"
    provider_payment_id: str      # Payment ID in provider
    amount: Decimal               # Payment amount
    currency: str                 # Currency code
    description: str              # Payment description
    status: str                   # Payment status
```

## Differences Between Stripe and MercadoPago

| Feature | Stripe | MercadoPago |
|---------|--------|-------------|
| Customer concept | ✅ Full customer API | ⚠️ Uses email as identifier |
| Cancel at period end | ✅ Supported | ❌ Always cancels immediately |
| Webhook verification | ✅ HMAC signature | ⚠️ API query validation |
| Subscriptions | Subscription API | Preapproval API |
| One-time payments | Checkout Session | Preference API |
| Global coverage | ✅ Worldwide | 🌎 Latin America focus |
| Local payment methods | Limited | ✅ Extensive (Pix, Boleto, etc.) |

## Adding a New Provider

To add a new payment provider:

### 1. Create Provider Class

Create a new file in `services/payment_providers/your_provider.py`:

```python
from .base_provider import PaymentProviderInterface

class YourProvider(PaymentProviderInterface):
    async def create_customer(self, ...):
        # Implementation
        pass

    # Implement all abstract methods
    # ...
```

### 2. Add to Enum

Update `enums.py`:

```python
class PaymentProvider(str, Enum):
    STRIPE = "stripe"
    MERCADOPAGO = "mercadopago"
    YOUR_PROVIDER = "your_provider"  # Add this
```

### 3. Register in Factory

Update `services/payment_providers/factory.py`:

```python
from .your_provider import YourProvider

class PaymentProviderFactory:
    _providers = {
        PaymentProvider.STRIPE: StripeProvider,
        PaymentProvider.MERCADOPAGO: MercadoPagoProvider,
        PaymentProvider.YOUR_PROVIDER: YourProvider,  # Add this
    }
```

### 4. Add Webhook Endpoint

Update `router.py`:

```python
@router.post("/webhooks/your_provider")
async def your_provider_webhook(request: Request, db: AsyncSession = Depends(async_get_db)):
    # Implementation
    pass
```

### 5. Add Settings

Update `core/config.py`:

```python
class YourProviderSettings(BaseSettings):
    YOUR_PROVIDER_API_KEY: str = config("YOUR_PROVIDER_API_KEY", default="")
```

## Testing

### Manual Testing with Stripe

```bash
# 1. Use Stripe test mode credentials
STRIPE_SECRET_KEY=sk_test_...

# 2. Use test card numbers
# Card: 4242 4242 4242 4242
# CVV: Any 3 digits
# Expiry: Any future date

# 3. Test webhooks locally with Stripe CLI
stripe listen --forward-to localhost:8000/api/v1/billing/webhooks/stripe
```

### Manual Testing with MercadoPago

```bash
# 1. Use MercadoPago test credentials
MERCADOPAGO_ACCESS_TOKEN=TEST-...

# 2. Use test card numbers (see Test Cards section above)

# 3. Test webhooks with ngrok
ngrok http 8000
# Use ngrok URL in MercadoPago webhook configuration
```

## Troubleshooting

### Webhook not receiving events

**Stripe:**
- Check that webhook is configured in Stripe dashboard
- Verify `STRIPE_WEBHOOK_SECRET` matches the dashboard
- Use Stripe CLI to test locally: `stripe listen --forward-to localhost:8000/api/v1/billing/webhooks/stripe`

**MercadoPago:**
- Verify webhook URL is publicly accessible (use ngrok for local testing)
- Check MercadoPago dashboard for webhook delivery attempts
- MercadoPago may send duplicate notifications - ensure idempotency

### Currency not supported

- **Stripe:** Supports most major currencies
- **MercadoPago:** Limited to Latin American currencies (ARS, MXN, BRL, CLP, COP, UYU)

### Rate Limits

- **Stripe:** Generous rate limits, rarely an issue
- **MercadoPago:** Lower rate limits than Stripe. Implement exponential backoff for retries.

## Resources

### Stripe
- [Stripe API Documentation](https://stripe.com/docs/api)
- [Stripe Webhooks Guide](https://stripe.com/docs/webhooks)
- [Test Card Numbers](https://stripe.com/docs/testing)

### MercadoPago
- [MercadoPago Developers](https://www.mercadopago.com/developers)
- [Subscriptions (Preapproval) API](https://www.mercadopago.com/developers/en/docs/subscriptions)
- [Checkout Pro API](https://www.mercadopago.com/developers/en/docs/checkout-pro)
- [IPN Webhooks](https://www.mercadopago.com/developers/en/docs/your-integrations/notifications/ipn)
- [Test Cards](https://www.mercadopago.com/developers/en/docs/sdks-library/server-side/test-cards)

## License

This extension is part of the FastAPI Boilerplate and follows the same MIT license.
