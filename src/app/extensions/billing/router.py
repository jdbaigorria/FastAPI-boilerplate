"""
Billing router with payment provider endpoints and webhooks.
"""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.db.database import async_get_db
from .services.payment_providers.factory import PaymentProviderFactory

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/billing", tags=["billing"])


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(async_get_db)
):
    """
    Webhook endpoint for Stripe events.

    Stripe will send notifications to this URL when:
    - A payment is completed
    - A subscription status changes
    - A payment fails
    - Other billing events occur

    Docs: https://stripe.com/docs/webhooks
    """
    try:
        payload = await request.body()
        sig_header = request.headers.get("stripe-signature", "")

        # Get webhook secret from settings
        from ...core.config import settings
        webhook_secret = settings.STRIPE_WEBHOOK_SECRET

        # Get provider and verify webhook
        provider = PaymentProviderFactory.get_by_name("stripe")
        event = await provider.verify_webhook(payload, sig_header, webhook_secret)

        # Process event
        await process_stripe_event(event, db)

        return {"status": "success"}

    except Exception as e:
        logger.error(f"Stripe webhook error: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/webhooks/mercadopago")
async def mercadopago_webhook(
    request: Request,
    db: AsyncSession = Depends(async_get_db)
):
    """
    Webhook endpoint for MercadoPago IPN (Instant Payment Notification).

    MercadoPago will send notifications to this URL when:
    - A payment is completed
    - A subscription status changes
    - A recurring charge occurs

    Docs: https://www.mercadopago.com/developers/en/docs/your-integrations/notifications/ipn
    """
    try:
        payload = await request.body()

        # MercadoPago doesn't use signature verification like Stripe
        provider = PaymentProviderFactory.get_by_name("mercadopago")
        event = await provider.verify_webhook(payload, "", "")

        # Process event
        await process_mercadopago_event(event, db)

        return {"status": "success"}

    except Exception as e:
        logger.error(f"MercadoPago webhook error: {e}")
        raise HTTPException(status_code=400, detail=str(e))


async def process_stripe_event(event: dict, db: AsyncSession):
    """
    Process Stripe webhook events.

    Args:
        event: The Stripe event object
        db: Database session
    """
    event_type = event.get("type")
    event_data = event.get("data", {}).get("object", {})

    logger.info(f"Processing Stripe event: {event_type}")

    if event_type == "checkout.session.completed":
        # Handle successful checkout
        await handle_stripe_checkout_completed(event_data, db)

    elif event_type == "customer.subscription.created":
        # Handle new subscription
        await handle_stripe_subscription_created(event_data, db)

    elif event_type == "customer.subscription.updated":
        # Handle subscription update
        await handle_stripe_subscription_updated(event_data, db)

    elif event_type == "customer.subscription.deleted":
        # Handle subscription cancellation
        await handle_stripe_subscription_deleted(event_data, db)

    elif event_type == "invoice.payment_succeeded":
        # Handle successful recurring payment
        await handle_stripe_invoice_payment_succeeded(event_data, db)

    elif event_type == "invoice.payment_failed":
        # Handle failed payment
        await handle_stripe_invoice_payment_failed(event_data, db)

    else:
        logger.warning(f"Unhandled Stripe event type: {event_type}")


async def process_mercadopago_event(event: dict, db: AsyncSession):
    """
    Process MercadoPago webhook events.

    Args:
        event: The MercadoPago event object
        db: Database session
    """
    event_type = event.get("type")
    event_data = event.get("data", {})

    logger.info(f"Processing MercadoPago event: {event_type}")

    if event_type == "payment":
        # Handle one-time payment completed
        await handle_mercadopago_payment(event_data, db)

    elif event_type == "subscription":
        # Handle subscription event
        await handle_mercadopago_subscription(event_data, db)

    else:
        logger.warning(f"Unhandled MercadoPago event type: {event_type}")


# Stripe event handlers
async def handle_stripe_checkout_completed(session_data: dict, db: AsyncSession):
    """Handle Stripe checkout completion"""
    logger.info(f"Stripe checkout completed: {session_data.get('id')}")
    # TODO: Implement logic to update subscription or payment in database
    pass


async def handle_stripe_subscription_created(subscription_data: dict, db: AsyncSession):
    """Handle Stripe subscription creation"""
    logger.info(f"Stripe subscription created: {subscription_data.get('id')}")
    # TODO: Implement logic to create subscription in database
    pass


async def handle_stripe_subscription_updated(subscription_data: dict, db: AsyncSession):
    """Handle Stripe subscription update"""
    logger.info(f"Stripe subscription updated: {subscription_data.get('id')}")
    # TODO: Implement logic to update subscription status in database
    pass


async def handle_stripe_subscription_deleted(subscription_data: dict, db: AsyncSession):
    """Handle Stripe subscription deletion"""
    logger.info(f"Stripe subscription deleted: {subscription_data.get('id')}")
    # TODO: Implement logic to mark subscription as cancelled in database
    pass


async def handle_stripe_invoice_payment_succeeded(invoice_data: dict, db: AsyncSession):
    """Handle successful Stripe invoice payment"""
    logger.info(f"Stripe invoice payment succeeded: {invoice_data.get('id')}")
    # TODO: Implement logic to record successful payment
    pass


async def handle_stripe_invoice_payment_failed(invoice_data: dict, db: AsyncSession):
    """Handle failed Stripe invoice payment"""
    logger.info(f"Stripe invoice payment failed: {invoice_data.get('id')}")
    # TODO: Implement logic to handle failed payment (notify user, update status)
    pass


# MercadoPago event handlers
async def handle_mercadopago_payment(payment_data: dict, db: AsyncSession):
    """
    Handle MercadoPago one-time payment completion.

    Args:
        payment_data: Payment data from MercadoPago
        db: Database session
    """
    payment_id = payment_data.get("id")
    status = payment_data.get("status")
    external_reference = payment_data.get("external_reference")  # tenant_id

    logger.info(f"MercadoPago payment: {payment_id} - Status: {status}")

    if status == "approved":
        # Payment approved - process accordingly
        logger.info(f"MercadoPago payment approved: {payment_id}")
        # TODO: Implement logic to add credits or activate features
        # tenant_id = UUID(external_reference) if external_reference else None
        # await add_credits_to_tenant(tenant_id, amount, db)

    elif status == "rejected":
        # Payment rejected
        logger.warning(f"MercadoPago payment rejected: {payment_id}")
        # TODO: Implement logic to handle rejected payment

    elif status == "pending":
        # Payment pending
        logger.info(f"MercadoPago payment pending: {payment_id}")
        # TODO: Implement logic to handle pending payment


async def handle_mercadopago_subscription(subscription_data: dict, db: AsyncSession):
    """
    Handle MercadoPago subscription events.

    Args:
        subscription_data: Subscription data from MercadoPago
        db: Database session
    """
    preapproval_id = subscription_data.get("id")
    status = subscription_data.get("status")
    external_reference = subscription_data.get("external_reference")

    logger.info(f"MercadoPago subscription event: {preapproval_id} - Status: {status}")

    if status == "authorized":
        # Subscription active
        logger.info(f"MercadoPago subscription authorized: {preapproval_id}")
        # TODO: Implement logic to activate subscription in database
        # tenant_id = UUID(external_reference) if external_reference else None
        # await activate_subscription(tenant_id, preapproval_id, db)

    elif status == "cancelled":
        # Subscription cancelled
        logger.info(f"MercadoPago subscription cancelled: {preapproval_id}")
        # TODO: Implement logic to deactivate subscription in database
        # tenant_id = UUID(external_reference) if external_reference else None
        # await deactivate_subscription(tenant_id, preapproval_id, db)

    elif status == "paused":
        # Subscription paused (payment failed)
        logger.warning(f"MercadoPago subscription paused: {preapproval_id}")
        # TODO: Implement logic to handle paused subscription
