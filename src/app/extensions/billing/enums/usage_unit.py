from enum import Enum


class UsageUnit(str, Enum):
    """
    Unidades de uso para billing basado en consumo.

    Define los tipos de recursos que pueden ser cobrados.
    """
    SURVEY = "survey"
    GENERATION = "generation"
    API_CALL = "api_call"
    STORAGE_GB = "storage_gb"
    USER_SEAT = "user_seat"
    EMAIL_SENT = "email_sent"
    SMS_SENT = "sms_sent"
    DOCUMENT_PROCESSED = "document_processed"
    VIDEO_MINUTE = "video_minute"
    CUSTOM = "custom"
