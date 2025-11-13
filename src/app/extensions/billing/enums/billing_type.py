from enum import Enum


class BillingType(str, Enum):
    """
    Tipos de billing soportados.

    - SUBSCRIPTION: Modelo de suscripción recurrente (mensual/anual)
    - USAGE_BASED: Modelo pay-per-use (paga por lo que usas)
    """
    SUBSCRIPTION = "subscription"
    USAGE_BASED = "usage_based"
