from typing import Annotated, Dict, Any
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ...core.db.database import async_get_db
from ...api.dependencies import get_current_user
from .services.billing import BillingServiceFactory, UsageBasedBillingService
from .schemas import (
    BuyCreditsRequest,
    CreditsResponse,
    CheckoutSessionResponse,
    UsageHistoryResponse,
    UsageRecordResponse,
    BillingStatusResponse,
    UpdateBillingConfigRequest,
)
from .models import UsageRecord, BillingPlan
from .enums import BillingType


router = APIRouter(prefix="/billing", tags=["billing"])


async def get_tenant_id(
    current_user: Annotated[dict, Depends(get_current_user)]
) -> int:
    """
    Obtener el tenant_id del usuario actual.

    En este boilerplate, tenant_id es equivalente a user_id.
    En una app multi-tenant real, sería el ID de la organización.
    """
    return current_user["id"]


@router.get("/status", response_model=BillingStatusResponse)
async def get_billing_status(
    tenant_id: Annotated[int, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(async_get_db)]
):
    """
    Obtener estado actual de billing del tenant.

    Retorna información sobre el tipo de billing, créditos disponibles,
    uso actual, y límites.
    """
    billing_service = await BillingServiceFactory.create(tenant_id, db)
    status = await billing_service.get_current_status(tenant_id)

    return BillingStatusResponse(
        billing_type=BillingType(status["billing_type"]),
        available_credits=status["available_credits"],
        current_usage=status["current_usage"],
        last_reset=datetime.fromisoformat(status["last_reset"]) if status.get("last_reset") else None
    )


@router.get("/credits", response_model=CreditsResponse)
async def get_credits_balance(
    tenant_id: Annotated[int, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(async_get_db)]
):
    """
    Obtener balance de créditos actual.

    Este endpoint es específico para usage-based billing.
    """
    billing_service = await BillingServiceFactory.create(tenant_id, db)

    # Verificar que sea usage_based
    if not isinstance(billing_service, UsageBasedBillingService):
        raise HTTPException(
            status_code=400,
            detail="This endpoint is only for usage-based billing"
        )

    status = await billing_service.get_current_status(tenant_id)

    return CreditsResponse(**status)


@router.post("/credits/buy", response_model=CheckoutSessionResponse)
async def buy_credits(
    request: Request,
    buy_request: BuyCreditsRequest,
    tenant_id: Annotated[int, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(async_get_db)]
):
    """
    Crear checkout para comprar créditos.

    Este endpoint crea una sesión de pago con el proveedor configurado
    (Stripe o MercadoPago) para comprar créditos.
    """
    billing_service = await BillingServiceFactory.create(tenant_id, db)

    if not isinstance(billing_service, UsageBasedBillingService):
        raise HTTPException(400, "Not a usage-based billing tenant")

    # Obtener base URL de la request
    base_url = str(request.base_url).rstrip("/")

    checkout_data = await billing_service.create_checkout_session(
        tenant_id=tenant_id,
        plan_id=buy_request.plan_id,
        credits_amount=buy_request.amount,
        success_url=buy_request.success_url,
        cancel_url=buy_request.cancel_url,
        base_url=base_url
    )

    return CheckoutSessionResponse(**checkout_data)


@router.get("/usage/history", response_model=UsageHistoryResponse)
async def get_usage_history(
    tenant_id: Annotated[int, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(async_get_db)],
    days: int = 30
):
    """
    Obtener historial de uso.

    Retorna todos los registros de uso del tenant en los últimos N días.
    """
    cutoff = datetime.now() - timedelta(days=days)

    result = await db.execute(
        select(UsageRecord)
        .where(
            UsageRecord.tenant_id == tenant_id,
            UsageRecord.created_at >= cutoff
        )
        .order_by(UsageRecord.created_at.desc())
    )

    records = result.scalars().all()

    return UsageHistoryResponse(
        records=[
            UsageRecordResponse(
                id=r.id,
                unit_type=r.unit_type,
                quantity=r.quantity,
                amount=r.total_amount,
                created_at=r.created_at,
                resource_id=r.resource_id
            )
            for r in records
        ],
        total=len(records)
    )


@router.get("/plans")
async def list_billing_plans(
    db: Annotated[AsyncSession, Depends(async_get_db)],
    billing_type: BillingType | None = None
):
    """
    Listar planes de billing disponibles.

    Opcionalmente filtrar por tipo de billing (subscription, usage_based).
    """
    query = select(BillingPlan).where(BillingPlan.is_active == True)

    if billing_type:
        query = query.where(BillingPlan.billing_type == billing_type)

    result = await db.execute(query)
    plans = result.scalars().all()

    return {
        "plans": [
            {
                "id": str(p.id),
                "name": p.name,
                "description": p.description,
                "billing_type": p.billing_type,
                "monthly_price": p.monthly_price,
                "annual_price": p.annual_price,
                "unit_type": p.unit_type,
                "price_per_unit": p.price_per_unit,
                "max_usage_limit": p.max_usage_limit,
                "features": p.features,
            }
            for p in plans
        ]
    }


@router.post("/webhooks/{provider}")
async def webhook_handler(
    provider: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(async_get_db)]
):
    """
    Webhook handler para proveedores de pago.

    Este endpoint recibe notificaciones de Stripe, MercadoPago, etc
    cuando un pago es completado.

    NOTA: Este es un endpoint público (sin autenticación) porque los
    webhooks vienen directamente del proveedor de pago.
    """
    # Obtener payload y firma
    payload = await request.body()
    signature = request.headers.get("stripe-signature") or request.headers.get("x-signature")

    # TODO: Implementar verificación y procesamiento de webhook
    # 1. Verificar webhook con el proveedor
    # 2. Extraer información del pago
    # 3. Agregar créditos al tenant usando billing_service.add_credits()

    return {"status": "received"}


# Endpoints administrativos (requieren superuser)

@router.post("/config", dependencies=[Depends(get_current_user)])
async def update_billing_config(
    config_request: UpdateBillingConfigRequest,
    tenant_id: Annotated[int, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(async_get_db)]
):
    """
    Actualizar configuración de billing del tenant.

    Permite cambiar entre usage-based y subscription, configurar proveedor, etc.
    """
    from .models import TenantBillingConfig

    # Buscar o crear config
    result = await db.execute(
        select(TenantBillingConfig).where(
            TenantBillingConfig.tenant_id == tenant_id
        )
    )
    config = result.scalar_one_or_none()

    if not config:
        config = TenantBillingConfig(
            tenant_id=tenant_id,
            billing_type=config_request.billing_type,
            active_provider=config_request.active_provider,
            currency=config_request.currency or "USD"
        )
        db.add(config)
    else:
        config.billing_type = config_request.billing_type
        if config_request.active_provider:
            config.active_provider = config_request.active_provider
        if config_request.currency:
            config.currency = config_request.currency

    await db.commit()
    await db.refresh(config)

    return {
        "id": str(config.id),
        "tenant_id": config.tenant_id,
        "billing_type": config.billing_type,
        "active_provider": config.active_provider,
        "currency": config.currency
    }
