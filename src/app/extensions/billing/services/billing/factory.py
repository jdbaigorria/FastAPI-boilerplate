import logging
from typing import Union
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from .base_billing import BaseBillingService
from .usage_based import UsageBasedBillingService
from ...models import TenantBillingConfig
from ...enums import BillingType

logger = logging.getLogger(__name__)


class BillingServiceFactory:
    """
    Factory para crear instancias de servicios de billing.

    Determina el tipo de billing del tenant y retorna el servicio apropiado.
    """

    @staticmethod
    async def create(
        tenant_id: Union[int, UUID],
        db: AsyncSession
    ) -> BaseBillingService:
        """
        Crear una instancia del servicio de billing apropiado para el tenant.

        Args:
            tenant_id: ID del tenant (puede ser int o UUID)
            db: Sesión de base de datos

        Returns:
            Instancia del servicio de billing (UsageBasedBillingService o SubscriptionBillingService)

        Raises:
            ValueError: Si no se encuentra configuración o tipo no soportado
        """
        # Convertir tenant_id a int si es UUID
        if isinstance(tenant_id, UUID):
            # Si es UUID, intentamos obtener el user por uuid y luego su id
            # Por ahora asumimos que tenant_id es el user.id directamente
            tenant_id_int = int(tenant_id)  # Esto fallará, pero es un placeholder
        else:
            tenant_id_int = tenant_id

        # Obtener configuración del tenant
        result = await db.execute(
            select(TenantBillingConfig).where(
                TenantBillingConfig.tenant_id == tenant_id_int
            )
        )
        config = result.scalar_one_or_none()

        # Si no existe config, crear una por defecto (usage_based)
        if not config:
            logger.info(f"No billing config found for tenant {tenant_id_int}, creating default")
            config = TenantBillingConfig(
                tenant_id=tenant_id_int,
                billing_type=BillingType.USAGE_BASED,
                currency="USD"
            )
            db.add(config)
            await db.commit()
            await db.refresh(config)

        # Crear servicio según tipo
        if config.billing_type == BillingType.USAGE_BASED:
            logger.info(f"Creating UsageBasedBillingService for tenant {tenant_id_int}")
            return UsageBasedBillingService(db)

        elif config.billing_type == BillingType.SUBSCRIPTION:
            # TODO: Implementar SubscriptionBillingService
            logger.warning(f"SubscriptionBillingService not implemented yet")
            raise NotImplementedError("Subscription billing service not implemented yet")

        else:
            raise ValueError(f"Unsupported billing type: {config.billing_type}")
