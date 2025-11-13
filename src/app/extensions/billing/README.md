# 💳 Billing Extension

Sistema completo de billing para FastAPI con soporte para **usage-based** (paga por uso) y **subscription** (próximamente).

## 📋 Características

- ✅ **Usage-Based Billing**: Sistema de créditos prepagados con descuento automático por uso
- ✅ **Multiple Payment Providers**: Soporte para Stripe y MercadoPago
- ✅ **Credit Management**: Compra, seguimiento y alertas de créditos
- ✅ **Usage Tracking**: Historial completo de uso con metadata
- ✅ **Quota Checking**: Verificación de créditos antes de permitir acciones
- ✅ **REST API**: Endpoints completos para gestión de billing
- 🔄 **Subscription Billing**: Próximamente

## 🏗️ Arquitectura

```
app/extensions/billing/
├── models/              # Modelos de base de datos
│   ├── billing_plan.py
│   ├── tenant_quota.py
│   ├── usage_record.py
│   └── tenant_billing_config.py
├── services/
│   ├── billing/        # Servicios de billing
│   │   ├── base_billing.py
│   │   ├── usage_based.py
│   │   └── factory.py
│   └── payment_providers/  # Proveedores de pago
│       ├── base_provider.py
│       ├── stripe_provider.py
│       ├── mercadopago_provider.py
│       └── factory.py
├── schemas/            # Esquemas Pydantic
├── enums/             # Enumeraciones
├── router.py          # Endpoints API
└── README.md
```

## 🚀 Uso Rápido

### 1. Configurar Billing para un Usuario

```python
from app.extensions.billing import BillingServiceFactory
from app.extensions.billing.enums import UsageUnit

# Obtener servicio de billing
billing_service = await BillingServiceFactory.create(
    tenant_id=user_id,
    db=db
)
```

### 2. Verificar Quota Antes de Uso

```python
# Verificar si el usuario tiene créditos suficientes
can_create = await billing_service.check_quota(
    tenant_id=user_id,
    unit_type=UsageUnit.SURVEY,
    quantity=1
)

if not can_create:
    raise HTTPException(402, "Insufficient credits")
```

### 3. Registrar Uso y Cobrar

```python
# Después de crear el recurso, registrar el uso
await billing_service.record_usage(
    tenant_id=user_id,
    user_id=user_id,
    unit_type=UsageUnit.SURVEY,
    quantity=1,
    resource_id=survey.id,
    metadata={"survey_title": survey.title}
)
```

### 4. Integración en Servicios

```python
from app.extensions.billing import BillingServiceFactory
from app.extensions.billing.enums import UsageUnit

class SurveyService:
    async def create_survey(
        self,
        survey_data: SurveyCreate,
        user_id: int,
        db: AsyncSession
    ):
        # 1. Obtener servicio de billing
        billing_service = await BillingServiceFactory.create(user_id, db)

        # 2. Verificar quota
        can_create = await billing_service.check_quota(
            tenant_id=user_id,
            unit_type=UsageUnit.SURVEY,
            quantity=1
        )

        if not can_create:
            raise HTTPException(402, "Insufficient credits")

        # 3. Crear recurso
        survey = await self.repository.create(survey_data)

        # 4. Registrar uso
        try:
            await billing_service.record_usage(
                tenant_id=user_id,
                user_id=user_id,
                unit_type=UsageUnit.SURVEY,
                quantity=1,
                resource_id=survey.id
            )
        except Exception as e:
            # Si falla el billing, revertir creación
            await self.repository.delete(survey.id)
            raise

        return survey
```

## 🔌 API Endpoints

### Obtener Balance de Créditos

```bash
GET /api/v1/billing/credits

Response:
{
  "billing_type": "usage_based",
  "available_credits": 45.50,
  "current_usage": 10,
  "last_reset": null,
  "recent_usage": [...]
}
```

### Comprar Créditos

```bash
POST /api/v1/billing/credits/buy
{
  "plan_id": "uuid",
  "amount": 50.00,
  "success_url": "https://myapp.com/success",
  "cancel_url": "https://myapp.com/cancel"
}

Response:
{
  "checkout_url": "https://checkout.stripe.com/...",
  "session_id": "cs_test_...",
  "provider": "stripe"
}
```

### Ver Historial de Uso

```bash
GET /api/v1/billing/usage/history?days=30

Response:
{
  "records": [
    {
      "id": "uuid",
      "unit_type": "survey",
      "quantity": 1,
      "amount": 0.50,
      "created_at": "2025-01-13T10:00:00",
      "resource_id": "uuid"
    }
  ],
  "total": 1
}
```

### Listar Planes

```bash
GET /api/v1/billing/plans?billing_type=usage_based

Response:
{
  "plans": [
    {
      "id": "uuid",
      "name": "Survey Plan",
      "billing_type": "usage_based",
      "unit_type": "survey",
      "price_per_unit": 0.50,
      "features": {}
    }
  ]
}
```

## 🗄️ Modelos de Base de Datos

### BillingPlan
Define precios y límites para diferentes tipos de uso.

```python
BillingPlan(
    name="Survey Plan",
    billing_type=BillingType.USAGE_BASED,
    unit_type=UsageUnit.SURVEY,
    price_per_unit=0.50,
    is_active=True
)
```

### TenantQuota
Almacena créditos y uso actual del usuario.

```python
TenantQuota(
    tenant_id=1,
    prepaid_credits=100.0,
    current_usage=10
)
```

### UsageRecord
Registro de cada uso con metadata.

```python
UsageRecord(
    tenant_id=1,
    user_id=1,
    unit_type=UsageUnit.SURVEY,
    quantity=1,
    unit_price=0.50,
    total_amount=0.50,
    resource_id=survey_id,
    metadata={"survey_title": "..."}
)
```

## ⚙️ Configuración

### 1. Crear Plan de Billing

```python
from app.extensions.billing.models import BillingPlan
from app.extensions.billing.enums import BillingType, UsageUnit

plan = BillingPlan(
    name="Survey Plan",
    description="Pay $0.50 per survey created",
    billing_type=BillingType.USAGE_BASED,
    unit_type=UsageUnit.SURVEY,
    price_per_unit=0.50,
    is_active=True
)

db.add(plan)
await db.commit()
```

### 2. Configurar Proveedor de Pago

```python
from app.extensions.billing.models import TenantBillingConfig
from app.extensions.billing.enums import BillingType

config = TenantBillingConfig(
    tenant_id=user_id,
    billing_type=BillingType.USAGE_BASED,
    active_provider="stripe",
    provider_config={
        "stripe": {
            "api_key": "sk_test_...",
            "webhook_secret": "whsec_..."
        }
    },
    currency="USD"
)

db.add(config)
await db.commit()
```

### 3. Agregar Créditos Iniciales

```python
from app.extensions.billing.models import TenantQuota

quota = TenantQuota(
    tenant_id=user_id,
    prepaid_credits=100.0,  # $100 de créditos iniciales
    current_usage=0
)

db.add(quota)
await db.commit()
```

## 🔧 Proveedores de Pago

### Stripe

```python
from app.extensions.billing.services.payment_providers import StripeProvider

provider = StripeProvider(
    api_key="sk_test_...",
    webhook_secret="whsec_..."
)

# Crear checkout
checkout = await provider.create_onetime_checkout(
    customer_id="cus_...",
    amount=Decimal("50.00"),
    description="Credits Purchase",
    success_url="https://...",
    cancel_url="https://..."
)
```

### MercadoPago

```python
from app.extensions.billing.services.payment_providers import MercadoPagoProvider

provider = MercadoPagoProvider(
    access_token="APP_USR-..."
)

# Similar API al de Stripe
```

## 📊 Tipos de Uso (UsageUnit)

```python
class UsageUnit(str, Enum):
    SURVEY = "survey"
    GENERATION = "generation"
    API_CALL = "api_call"
    STORAGE_GB = "storage_gb"
    USER_SEAT = "user_seat"
    EMAIL_SENT = "email_sent"
    SMS_SENT = "sms_sent"
    DOCUMENT_PROCESSED = "document_processed"
    VIDEO_MINUTE = "video_minute"
    CUSTOM = "custom"
```

## 🧪 Testing

```bash
# Ejecutar tests
pytest tests/test_billing.py -v

# Tests específicos
pytest tests/test_billing.py::TestUsageBasedBillingService -v
```

## 🚨 Manejo de Errores

### InsufficientCreditsError (402)
Se lanza cuando no hay créditos suficientes.

```python
from app.extensions.billing.services.billing import InsufficientCreditsError

try:
    await billing_service.record_usage(...)
except InsufficientCreditsError as e:
    # e.status_code == 402
    # e.detail == "Insufficient credits. Required: $0.50, Available: $0.25"
    pass
```

## 📝 Migraciones

```bash
# Aplicar migración
alembic upgrade head

# La migración crea:
# - Tablas: billing_plan, tenant_quota, usage_record, tenant_billing_config
# - Enums: billing_type, usage_unit
```

## 🔒 Seguridad

- Los endpoints requieren autenticación (JWT token)
- El webhook endpoint es público pero verifica la firma del proveedor
- Los créditos se descuentan en transacciones atómicas
- Si falla el registro de uso, se puede revertir la creación del recurso

## 🎯 Próximas Funcionalidades

- [ ] Subscription billing (suscripciones recurrentes)
- [ ] Auto-recarga de créditos
- [ ] Alertas por email/webhook de balance bajo
- [ ] Dashboard de analytics de uso
- [ ] Soporte para más proveedores (PayPal, etc)
- [ ] Descuentos y promociones
- [ ] Invoicing automático

## 📚 Ejemplos Adicionales

Ver ejemplos completos en:
- `tests/test_billing.py` - Tests unitarios
- `router.py` - Implementación de endpoints
- `services/billing/usage_based.py` - Lógica de negocio

## 🤝 Contribuir

Para agregar un nuevo tipo de uso:

1. Agregar enum en `enums/usage_unit.py`
2. Crear plan en la base de datos
3. Integrar en tu servicio usando `check_quota` y `record_usage`

## 📄 Licencia

Ver LICENSE.md en la raíz del proyecto.
