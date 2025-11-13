from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from uuid import UUID
from decimal import Decimal


class BasePaymentProvider(ABC):
    """
    Interfaz base para proveedores de pago.

    Todos los proveedores (Stripe, MercadoPago, etc) deben implementar estos métodos.
    """

    @abstractmethod
    def get_provider_name(self) -> str:
        """Retorna el nombre del proveedor (stripe, mercadopago, etc)"""
        pass

    @abstractmethod
    async def create_customer(
        self,
        tenant_id: UUID,
        email: str,
        name: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """
        Crear un customer en el proveedor de pago.

        Args:
            tenant_id: ID del tenant
            email: Email del cliente
            name: Nombre del cliente
            metadata: Metadata adicional

        Returns:
            Customer ID del proveedor
        """
        pass

    @abstractmethod
    async def create_subscription(
        self,
        customer_id: str,
        price_id: str,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Crear una suscripción recurrente.

        Args:
            customer_id: ID del customer en el proveedor
            price_id: ID del precio/plan en el proveedor
            metadata: Metadata adicional

        Returns:
            Dict con información de la suscripción
        """
        pass

    @abstractmethod
    async def create_onetime_checkout(
        self,
        customer_id: str,
        amount: Decimal,
        description: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Crear un checkout de pago único (para comprar créditos).

        Args:
            customer_id: ID del customer
            amount: Monto a cobrar
            description: Descripción del pago
            success_url: URL de éxito
            cancel_url: URL de cancelación
            metadata: Metadata adicional

        Returns:
            Dict con checkout_url y session_id
        """
        pass

    @abstractmethod
    async def cancel_subscription(self, subscription_id: str) -> bool:
        """
        Cancelar una suscripción.

        Args:
            subscription_id: ID de la suscripción en el proveedor

        Returns:
            True si se canceló correctamente
        """
        pass

    @abstractmethod
    async def verify_webhook(self, payload: bytes, signature: str) -> Dict[str, Any]:
        """
        Verificar y parsear un webhook del proveedor.

        Args:
            payload: Payload del webhook
            signature: Firma del webhook

        Returns:
            Dict con datos del evento verificado
        """
        pass
