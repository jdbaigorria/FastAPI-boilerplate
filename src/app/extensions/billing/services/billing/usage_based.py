from typing import Optional, Dict, Any
from uuid import UUID
from decimal import Decimal
from datetime import datetime, timedelta
import logging

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException

from .base_billing import BaseBillingService
from ...models import (
    BillingPlan,
    TenantQuota,
    UsageRecord,
    TenantBillingConfig
)
from ...enums import UsageUnit, BillingType
from ..payment_providers.factory import PaymentProviderFactory

logger = logging.getLogger(__name__)


class InsufficientCreditsError(HTTPException):
    """Error cuando no hay créditos suficientes"""

    def __init__(self, required: float, available: float):
        super().__init__(
            status_code=402,  # Payment Required
            detail=f"Insufficient credits. Required: ${required:.2f}, Available: ${available:.2f}"
        )


class UsageBasedBillingService(BaseBillingService):
    """
    Implementación para modelo de billing PAY-PER-USE.

    Usuario compra créditos prepagados y se descuentan por cada uso.

    Flujo típico:
    1. Usuario compra créditos (ej: $50)
    2. Al crear recurso, se verifica si tiene créditos
    3. Se descuentan créditos y se registra uso
    4. Usuario puede comprar más créditos cuando quiera
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_checkout_session(
        self,
        tenant_id: UUID,
        plan_id: UUID,
        credits_amount: float = 50.0,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Crear sesión de checkout para comprar créditos.

        Args:
            tenant_id: ID del tenant
            plan_id: ID del plan (define unit_type y price)
            credits_amount: Monto de créditos a comprar

        Returns:
            {
                "checkout_url": "...",
                "session_id": "...",
                "provider": "stripe" | "mercadopago"
            }
        """
        logger.info(f"Creating usage-based checkout for tenant {tenant_id}")

        # 1. Obtener configuración del tenant
        config = await self._get_billing_config(int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id)

        # 2. Obtener proveedor de pago
        provider = await PaymentProviderFactory.create(
            int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id,
            self.db
        )

        # 3. Obtener o crear customer
        customer_id = await self._get_or_create_customer(
            int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id,
            provider
        )

        # 4. Preparar metadata
        metadata = {
            "tenant_id": str(tenant_id),
            "plan_id": str(plan_id),
            "credits_amount": credits_amount,
            "billing_type": "usage_based",
            "currency": config.currency,
            "webhook_url": f"{kwargs.get('base_url', '')}/api/v1/billing/webhooks/{provider.get_provider_name()}"
        }

        # 5. Crear checkout de pago único
        checkout_data = await provider.create_onetime_checkout(
            customer_id=customer_id,
            amount=Decimal(str(credits_amount)),
            description=f"Credits Purchase - ${credits_amount}",
            success_url=kwargs.get("success_url", ""),
            cancel_url=kwargs.get("cancel_url", ""),
            metadata=metadata
        )

        return checkout_data

    async def record_usage(
        self,
        tenant_id: UUID,
        user_id: UUID,
        unit_type: UsageUnit,
        quantity: int,
        resource_id: Optional[UUID] = None,
        metadata: Optional[Dict] = None
    ) -> bool:
        """
        Registrar uso y DESCONTAR créditos.

        Este es el método principal que se llama después de que
        el usuario usa un recurso (crea encuesta, genera contenido, etc).

        Args:
            tenant_id: ID del tenant
            user_id: ID del usuario que usó el recurso
            unit_type: Tipo de unidad (survey, generation, etc)
            quantity: Cantidad de unidades usadas
            resource_id: ID del recurso creado (opcional)
            metadata: Metadata adicional (opcional)

        Returns:
            True si se registró correctamente

        Raises:
            InsufficientCreditsError: Si no hay créditos suficientes
        """
        logger.info(f"Recording usage for tenant {tenant_id}: {quantity}x {unit_type}")

        # 1. Obtener plan para saber el precio
        plan = await self._get_usage_plan(unit_type)

        if not plan:
            raise ValueError(f"No plan found for unit type: {unit_type}")

        # 2. Calcular costo
        unit_price = plan.price_per_unit
        total_cost = Decimal(str(unit_price)) * quantity

        logger.info(f"Usage cost: {quantity} x ${unit_price} = ${total_cost}")

        # 3. Obtener quota actual
        quota = await self._get_or_create_quota(
            int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id
        )

        # 4. Verificar créditos disponibles
        if quota.prepaid_credits < float(total_cost):
            logger.warning(
                f"Insufficient credits for tenant {tenant_id}: "
                f"need ${total_cost}, have ${quota.prepaid_credits}"
            )
            raise InsufficientCreditsError(
                required=float(total_cost),
                available=quota.prepaid_credits
            )

        # 5. Descontar créditos
        quota.prepaid_credits -= float(total_cost)
        quota.current_usage += quantity
        quota.updated_at = datetime.now()

        # 6. Crear registro de uso
        usage_record = UsageRecord(
            tenant_id=int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id,
            user_id=int(user_id) if isinstance(user_id, (str, UUID)) else user_id,
            unit_type=unit_type,
            quantity=quantity,
            unit_price=unit_price,
            total_amount=float(total_cost),
            resource_id=resource_id,
            metadata=metadata or {},
            is_charged=True,
            charged_at=datetime.now()
        )

        self.db.add(usage_record)

        # 7. Commit transacción
        await self.db.commit()

        logger.info(
            f"Usage recorded successfully. "
            f"New balance: ${quota.prepaid_credits:.2f}"
        )

        # 8. Verificar si balance está bajo y enviar alerta
        if quota.prepaid_credits < 5.0:  # Threshold configurable
            await self._send_low_balance_alert(
                int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id,
                quota.prepaid_credits
            )

        return True

    async def check_quota(
        self,
        tenant_id: UUID,
        unit_type: UsageUnit,
        quantity: int = 1
    ) -> bool:
        """
        Verificar si el tenant tiene créditos suficientes para usar recurso.

        Este método se llama ANTES de permitir la acción.

        Args:
            tenant_id: ID del tenant
            unit_type: Tipo de unidad a usar
            quantity: Cantidad a usar

        Returns:
            True si tiene créditos suficientes, False si no
        """
        logger.info(f"Checking quota for tenant {tenant_id}: {quantity}x {unit_type}")

        # 1. Obtener plan para saber el precio
        plan = await self._get_usage_plan(unit_type)

        if not plan:
            logger.warning(f"No plan found for unit type: {unit_type}")
            return False

        # 2. Calcular costo requerido
        required_credits = plan.price_per_unit * quantity

        # 3. Obtener quota actual
        quota = await self._get_or_create_quota(
            int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id
        )

        # 4. Comparar
        has_enough = quota.prepaid_credits >= required_credits

        logger.info(
            f"Quota check result: {has_enough} "
            f"(need ${required_credits:.2f}, have ${quota.prepaid_credits:.2f})"
        )

        return has_enough

    async def get_current_status(self, tenant_id: UUID) -> Dict[str, Any]:
        """
        Obtener estado actual de créditos del tenant.

        Returns:
            {
                "billing_type": "usage_based",
                "available_credits": 45.50,
                "current_usage": 10,
                "last_reset": "2025-01-01T00:00:00",
                "recent_usage": [...]
            }
        """
        logger.info(f"Getting billing status for tenant {tenant_id}")

        # Obtener quota
        quota = await self._get_or_create_quota(
            int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id
        )

        # Obtener uso reciente (últimos 30 días)
        recent_usage = await self._get_recent_usage(
            int(tenant_id) if isinstance(tenant_id, (str, UUID)) else tenant_id,
            days=30
        )

        return {
            "billing_type": "usage_based",
            "available_credits": quota.prepaid_credits,
            "current_usage": quota.current_usage,
            "last_reset": quota.last_reset.isoformat() if quota.last_reset else None,
            "recent_usage": [
                {
                    "id": str(record.id),
                    "unit_type": record.unit_type,
                    "quantity": record.quantity,
                    "amount": record.total_amount,
                    "created_at": record.created_at.isoformat(),
                    "resource_id": str(record.resource_id) if record.resource_id else None
                }
                for record in recent_usage
            ]
        }

    async def add_credits(
        self,
        tenant_id: int,
        amount: float,
        payment_id: str,
        provider: str
    ) -> bool:
        """
        Agregar créditos al tenant (llamado desde webhook después de pago).

        Args:
            tenant_id: ID del tenant
            amount: Monto de créditos a agregar
            payment_id: ID del pago del proveedor
            provider: Nombre del proveedor (stripe, mercadopago)

        Returns:
            True si se agregaron correctamente
        """
        logger.info(f"Adding ${amount} credits to tenant {tenant_id}")

        quota = await self._get_or_create_quota(tenant_id)

        quota.prepaid_credits += amount
        quota.updated_at = datetime.now()

        # TODO: Crear registro de transacción
        # CreditTransaction(
        #     tenant_id=tenant_id,
        #     amount=amount,
        #     type="purchase",
        #     payment_id=payment_id,
        #     provider=provider
        # )

        await self.db.commit()

        logger.info(f"Credits added successfully. New balance: ${quota.prepaid_credits:.2f}")

        return True

    # Métodos privados auxiliares

    async def _get_billing_config(self, tenant_id: int) -> TenantBillingConfig:
        """Obtener configuración de billing del tenant"""
        result = await self.db.execute(
            select(TenantBillingConfig).where(
                TenantBillingConfig.tenant_id == tenant_id
            )
        )
        config = result.scalar_one_or_none()

        if not config:
            # Crear config por defecto
            config = TenantBillingConfig(
                tenant_id=tenant_id,
                billing_type=BillingType.USAGE_BASED,
                currency="USD"
            )
            self.db.add(config)
            await self.db.commit()
            await self.db.refresh(config)

        return config

    async def _get_or_create_quota(self, tenant_id: int) -> TenantQuota:
        """Obtener o crear quota del tenant"""
        result = await self.db.execute(
            select(TenantQuota).where(TenantQuota.tenant_id == tenant_id)
        )
        quota = result.scalar_one_or_none()

        if not quota:
            quota = TenantQuota(
                tenant_id=tenant_id,
                prepaid_credits=0.0,
                current_usage=0
            )
            self.db.add(quota)
            await self.db.commit()
            await self.db.refresh(quota)

        return quota

    async def _get_usage_plan(self, unit_type: UsageUnit) -> Optional[BillingPlan]:
        """Obtener plan para un tipo de unidad"""
        result = await self.db.execute(
            select(BillingPlan).where(
                BillingPlan.billing_type == BillingType.USAGE_BASED,
                BillingPlan.unit_type == unit_type,
                BillingPlan.is_active == True
            )
        )
        return result.scalar_one_or_none()

    async def _get_recent_usage(self, tenant_id: int, days: int = 30):
        """Obtener uso reciente"""
        cutoff_date = datetime.now() - timedelta(days=days)

        result = await self.db.execute(
            select(UsageRecord)
            .where(
                UsageRecord.tenant_id == tenant_id,
                UsageRecord.created_at >= cutoff_date
            )
            .order_by(UsageRecord.created_at.desc())
            .limit(50)
        )
        return result.scalars().all()

    async def _get_or_create_customer(self, tenant_id: int, provider):
        """Obtener o crear customer en el proveedor"""
        config = await self._get_billing_config(tenant_id)
        provider_name = provider.get_provider_name()

        # Verificar si ya existe customer_id
        provider_config = config.provider_config or {}
        if provider_name in provider_config and "customer_id" in provider_config[provider_name]:
            return provider_config[provider_name]["customer_id"]

        # Crear nuevo customer
        # TODO: Obtener info del tenant para crear customer
        tenant_email = f"tenant-{tenant_id}@example.com"  # Placeholder
        tenant_name = f"Tenant {tenant_id}"

        customer_id = await provider.create_customer(
            tenant_id=UUID(int=tenant_id) if isinstance(tenant_id, int) else tenant_id,
            email=tenant_email,
            name=tenant_name
        )

        # Guardar customer_id
        if provider_name not in provider_config:
            provider_config[provider_name] = {}

        provider_config[provider_name]["customer_id"] = customer_id
        config.provider_config = provider_config

        await self.db.commit()

        return customer_id

    async def _send_low_balance_alert(self, tenant_id: int, balance: float):
        """Enviar alerta de balance bajo"""
        logger.warning(f"Low balance alert for tenant {tenant_id}: ${balance:.2f}")

        # TODO: Implementar notificación
        # - Email
        # - Webhook
        # - Push notification
        # - In-app notification
        pass
