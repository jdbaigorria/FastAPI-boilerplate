from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from ...enums import UsageUnit


class BaseBillingService(ABC):
    """
    Interfaz base para servicios de billing.

    Todos los tipos de billing (subscription, usage_based) deben implementar estos métodos.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    @abstractmethod
    async def create_checkout_session(
        self,
        tenant_id: UUID,
        plan_id: UUID,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Crear sesión de checkout para iniciar un pago.

        Args:
            tenant_id: ID del tenant (usuario)
            plan_id: ID del plan a contratar
            **kwargs: Parámetros adicionales (success_url, cancel_url, etc)

        Returns:
            Dict con checkout_url, session_id, y provider
        """
        pass

    @abstractmethod
    async def check_quota(
        self,
        tenant_id: UUID,
        unit_type: UsageUnit,
        quantity: int = 1
    ) -> bool:
        """
        Verificar si el tenant puede usar un recurso.

        Args:
            tenant_id: ID del tenant
            unit_type: Tipo de recurso a usar
            quantity: Cantidad a usar

        Returns:
            True si puede usar el recurso, False si no
        """
        pass

    @abstractmethod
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
        Registrar uso de un recurso.

        Args:
            tenant_id: ID del tenant
            user_id: ID del usuario que usó el recurso
            unit_type: Tipo de recurso usado
            quantity: Cantidad usada
            resource_id: ID del recurso creado (opcional)
            metadata: Metadata adicional (opcional)

        Returns:
            True si se registró correctamente
        """
        pass

    @abstractmethod
    async def get_current_status(self, tenant_id: UUID) -> Dict[str, Any]:
        """
        Obtener estado actual de billing del tenant.

        Args:
            tenant_id: ID del tenant

        Returns:
            Dict con información del estado actual (créditos, uso, límites, etc)
        """
        pass
