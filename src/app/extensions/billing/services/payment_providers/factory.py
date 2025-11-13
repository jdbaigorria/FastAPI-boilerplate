import logging
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from .base_provider import BasePaymentProvider
from .stripe_provider import StripeProvider
from .mercadopago_provider import MercadoPagoProvider
from ...models import TenantBillingConfig

logger = logging.getLogger(__name__)


class PaymentProviderFactory:
    """
    Factory para crear instancias de proveedores de pago.

    Obtiene la configuración del tenant y crea el proveedor apropiado.
    """

    @staticmethod
    async def create(
        tenant_id: int,
        db: AsyncSession,
        provider_name: Optional[str] = None
    ) -> BasePaymentProvider:
        """
        Crear una instancia del proveedor de pago.

        Args:
            tenant_id: ID del tenant
            db: Sesión de base de datos
            provider_name: Nombre del proveedor (opcional, se obtiene de config si no se provee)

        Returns:
            Instancia del proveedor de pago

        Raises:
            ValueError: Si no se encuentra configuración o proveedor no soportado
        """
        # Obtener configuración del tenant
        result = await db.execute(
            select(TenantBillingConfig).where(
                TenantBillingConfig.tenant_id == tenant_id
            )
        )
        config = result.scalar_one_or_none()

        if not config:
            raise ValueError(f"No billing config found for tenant {tenant_id}")

        # Determinar proveedor a usar
        provider = provider_name or config.active_provider

        if not provider:
            raise ValueError(f"No payment provider configured for tenant {tenant_id}")

        # Obtener configuración del proveedor
        provider_config = config.provider_config.get(provider, {})

        # Crear instancia del proveedor
        if provider == "stripe":
            api_key = provider_config.get("api_key")
            webhook_secret = provider_config.get("webhook_secret")

            if not api_key:
                raise ValueError(f"Stripe API key not configured for tenant {tenant_id}")

            return StripeProvider(api_key=api_key, webhook_secret=webhook_secret)

        elif provider == "mercadopago":
            access_token = provider_config.get("access_token")

            if not access_token:
                raise ValueError(f"MercadoPago access token not configured for tenant {tenant_id}")

            return MercadoPagoProvider(access_token=access_token)

        else:
            raise ValueError(f"Unsupported payment provider: {provider}")

    @staticmethod
    def create_from_config(
        provider_name: str,
        api_key: str,
        **kwargs
    ) -> BasePaymentProvider:
        """
        Crear instancia del proveedor directamente desde configuración.

        Útil para testing o inicialización manual.

        Args:
            provider_name: Nombre del proveedor (stripe, mercadopago)
            api_key: API key o access token
            **kwargs: Parámetros adicionales (webhook_secret, etc)

        Returns:
            Instancia del proveedor de pago
        """
        if provider_name == "stripe":
            return StripeProvider(
                api_key=api_key,
                webhook_secret=kwargs.get("webhook_secret")
            )
        elif provider_name == "mercadopago":
            return MercadoPagoProvider(access_token=api_key)
        else:
            raise ValueError(f"Unsupported payment provider: {provider_name}")
