"""
Payment provider factory.

Factory pattern for instantiating the correct payment provider based on
tenant configuration or provider name.
"""
from typing import Dict, Type
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...enums import PaymentProvider
from ...models import TenantBillingConfig
from .base_provider import PaymentProviderInterface
from .mercadopago_provider import MercadoPagoProvider
from .stripe_provider import StripeProvider


class PaymentProviderFactory:
    """Factory for instantiating payment providers"""

    _providers: Dict[PaymentProvider, Type[PaymentProviderInterface]] = {
        PaymentProvider.STRIPE: StripeProvider,
        PaymentProvider.MERCADOPAGO: MercadoPagoProvider,
    }

    @classmethod
    async def create(
        cls,
        tenant_id: UUID,
        db: AsyncSession
    ) -> PaymentProviderInterface:
        """
        Create payment provider based on tenant configuration.

        Args:
            tenant_id: The tenant's UUID
            db: Database session

        Returns:
            PaymentProviderInterface: Instantiated payment provider

        Raises:
            ValueError: If provider is not supported
        """
        # Obtener configuración del tenant
        query = select(TenantBillingConfig).where(
            TenantBillingConfig.tenant_id == tenant_id
        )
        result = await db.execute(query)
        config = result.scalar_one_or_none()

        if not config:
            # Default a Stripe si no hay config
            provider_type = PaymentProvider.STRIPE
        else:
            provider_type = config.payment_provider

        # Instanciar proveedor
        provider_class = cls._providers.get(provider_type)

        if not provider_class:
            raise ValueError(f"Unknown payment provider: {provider_type}")

        return provider_class()

    @classmethod
    def get_by_name(cls, provider_name: str) -> PaymentProviderInterface:
        """
        Get provider instance by name (useful for webhooks).

        Args:
            provider_name: Name of the provider (e.g., "stripe", "mercadopago")

        Returns:
            PaymentProviderInterface: Instantiated payment provider

        Raises:
            ValueError: If provider is not supported
        """
        provider_enum = PaymentProvider(provider_name.lower())
        provider_class = cls._providers.get(provider_enum)

        if not provider_class:
            raise ValueError(f"Unknown payment provider: {provider_name}")

        return provider_class()
