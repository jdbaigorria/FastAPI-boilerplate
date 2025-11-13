"""
MercadoPago payment provider implementation.

Docs: https://www.mercadopago.com/developers
"""
import json
import logging
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import UUID

try:
    import mercadopago
except ImportError:
    mercadopago = None

from .base_provider import PaymentProviderInterface

logger = logging.getLogger(__name__)


class MercadoPagoProvider(PaymentProviderInterface):
    """
    Implementation of MercadoPago as a payment provider.

    MercadoPago is widely used in Latin America and supports local payment methods
    in Argentina, Mexico, Brazil, Chile, Colombia, and Uruguay.
    """

    def __init__(self, access_token: str = None):
        if mercadopago is None:
            raise ImportError("mercadopago package is required. Install with: pip install mercadopago")

        # Initialize MercadoPago SDK
        from .....core.config import settings
        self.sdk = mercadopago.SDK(access_token or settings.MERCADOPAGO_ACCESS_TOKEN)
        self.public_key = settings.MERCADOPAGO_PUBLIC_KEY

    async def create_customer(
        self,
        tenant_id: UUID,
        email: str,
        name: str,
        metadata: Optional[Dict] = None
    ) -> str:
        """
        Create customer in MercadoPago.

        Note: MercadoPago uses the email as identifier principal,
        no tiene concepto de "customer" como Stripe.
        Retornamos el email como customer_id.
        """
        logger.info(f"Creating MercadoPago customer for tenant {tenant_id}")

        # En MercadoPago, usamos el email directamente
        # No hay API de "customers" como en Stripe
        # Opcionalmente se puede crear un "payer" pero no es necesario

        return email

    async def create_subscription_checkout(
        self,
        customer_id: str,  # Es el email en MP
        price_id: str,
        plan_name: str,
        amount: Decimal,
        interval: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Crear checkout para suscripción en MercadoPago usando Preapproval.

        Docs: https://www.mercadopago.com/developers/en/docs/subscriptions
        """
        logger.info(f"Creating MercadoPago subscription checkout for {customer_id}")

        # Mapear intervalo
        frequency_type = "months" if interval == "month" else "years"

        # Datos del preapproval (suscripción)
        preapproval_data = {
            "reason": plan_name,
            "auto_recurring": {
                "frequency": 1,
                "frequency_type": frequency_type,
                "transaction_amount": float(amount),
                "currency_id": metadata.get("currency", "USD") if metadata else "USD",
            },
            "payer_email": customer_id,  # Email del pagador
            "back_url": success_url,
            "status": "pending",
        }

        # Agregar metadata si existe
        if metadata:
            preapproval_data["external_reference"] = metadata.get("tenant_id", "")

        try:
            # Crear preapproval
            response = self.sdk.preapproval().create(preapproval_data)

            if response["status"] == 201:
                preapproval = response["response"]

                return {
                    "checkout_url": preapproval["init_point"],
                    "session_id": preapproval["id"],
                    "provider": "mercadopago"
                }
            else:
                logger.error(f"MercadoPago preapproval error: {response}")
                raise Exception(f"Failed to create MercadoPago subscription: {response}")

        except Exception as e:
            logger.error(f"MercadoPago API error: {e}")
            raise

    async def create_onetime_checkout(
        self,
        customer_id: str,  # Email
        amount: Decimal,
        description: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Crear checkout para pago único en MercadoPago usando Preference.

        Docs: https://www.mercadopago.com/developers/en/docs/checkout-pro
        """
        logger.info(f"Creating MercadoPago one-time checkout for {customer_id}")

        # Datos de la preferencia
        preference_data = {
            "items": [
                {
                    "title": description,
                    "quantity": 1,
                    "unit_price": float(amount),
                    "currency_id": metadata.get("currency", "USD") if metadata else "USD"
                }
            ],
            "payer": {
                "email": customer_id
            },
            "back_urls": {
                "success": success_url,
                "failure": cancel_url,
                "pending": success_url
            },
            "auto_return": "approved",
        }

        # Agregar notification_url si está en metadata
        if metadata and metadata.get("webhook_url"):
            preference_data["notification_url"] = metadata.get("webhook_url")

        # Agregar external_reference
        if metadata:
            preference_data["external_reference"] = metadata.get("tenant_id", "")

        try:
            response = self.sdk.preference().create(preference_data)

            if response["status"] == 201:
                preference = response["response"]

                return {
                    "checkout_url": preference["init_point"],
                    "session_id": preference["id"],
                    "provider": "mercadopago"
                }
            else:
                logger.error(f"MercadoPago preference error: {response}")
                raise Exception(f"Failed to create MercadoPago payment: {response}")

        except Exception as e:
            logger.error(f"MercadoPago API error: {e}")
            raise

    async def cancel_subscription(
        self,
        subscription_id: str,
        immediate: bool = False
    ) -> bool:
        """
        Cancelar suscripción en MercadoPago.

        Nota: MercadoPago no tiene concepto de "cancel_at_period_end",
        siempre cancela inmediatamente.
        """
        logger.info(f"Canceling MercadoPago subscription {subscription_id}")

        try:
            response = self.sdk.preapproval().update(
                subscription_id,
                {"status": "cancelled"}
            )

            return response["status"] == 200

        except Exception as e:
            logger.error(f"Failed to cancel MercadoPago subscription: {e}")
            return False

    async def verify_webhook(
        self,
        payload: bytes,
        signature: str,
        secret: str
    ) -> Dict[str, Any]:
        """
        Verificar y parsear webhook de MercadoPago.

        Nota: MercadoPago usa IPN (Instant Payment Notification).
        No usa firma HMAC como Stripe, en su lugar enviamos el ID
        y consultamos la API para validar.

        Docs: https://www.mercadopago.com/developers/en/docs/your-integrations/notifications/ipn
        """
        try:
            # Parsear payload
            data = json.loads(payload)

            notification_type = data.get("type")

            # Validar según tipo de notificación
            if notification_type == "payment":
                payment_id = data.get("data", {}).get("id")

                if not payment_id:
                    raise ValueError("Missing payment ID in webhook")

                # Consultar API para validar
                payment_response = self.sdk.payment().get(payment_id)

                if payment_response["status"] == 200:
                    return {
                        "type": "payment",
                        "data": payment_response["response"]
                    }
                else:
                    raise ValueError(f"Failed to validate payment: {payment_response}")

            elif notification_type == "subscription_preapproval":
                preapproval_id = data.get("data", {}).get("id")

                if not preapproval_id:
                    raise ValueError("Missing preapproval ID in webhook")

                # Consultar API para validar
                preapproval_response = self.sdk.preapproval().get(preapproval_id)

                if preapproval_response["status"] == 200:
                    return {
                        "type": "subscription",
                        "data": preapproval_response["response"]
                    }
                else:
                    raise ValueError(f"Failed to validate subscription: {preapproval_response}")

            else:
                logger.warning(f"Unknown MercadoPago notification type: {notification_type}")
                return {"type": "unknown", "data": data}

        except Exception as e:
            logger.error(f"Invalid MercadoPago webhook: {e}")
            raise ValueError(f"Invalid MercadoPago webhook: {e}")

    async def get_subscription_status(
        self,
        subscription_id: str
    ) -> Dict[str, Any]:
        """Obtener estado de suscripción en MercadoPago"""

        try:
            response = self.sdk.preapproval().get(subscription_id)

            if response["status"] == 200:
                preapproval = response["response"]

                # Mapear estados de MP a nuestros estados
                status_map = {
                    "authorized": "active",
                    "paused": "past_due",
                    "cancelled": "canceled",
                    "pending": "incomplete"
                }

                return {
                    "status": status_map.get(preapproval["status"], "unknown"),
                    "next_payment_date": preapproval.get("next_payment_date"),
                    "raw_status": preapproval["status"]
                }
            else:
                raise Exception(f"Failed to get subscription status: {response}")

        except Exception as e:
            logger.error(f"Failed to get MercadoPago subscription status: {e}")
            raise

    def get_provider_name(self) -> str:
        """Nombre del proveedor"""
        return "mercadopago"
