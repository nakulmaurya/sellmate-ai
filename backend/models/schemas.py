from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class Platform(str, Enum):
    WHATSAPP = "whatsapp"
    INSTAGRAM = "instagram"


class ConversationState(str, Enum):
    IDLE = "IDLE"
    GREETING = "GREETING"
    BROWSING = "BROWSING"
    NEGOTIATING = "NEGOTIATING"
    COMMITTED = "COMMITTED"
    HANDED_OFF = "HANDED_OFF"
    PAID = "PAID"
    COMPLAINT = "COMPLAINT"
    ESCALATED = "ESCALATED"
    BLOCKED = "BLOCKED"


class Intent(str, Enum):
    GREETING = "GREETING"
    BROWSE_CATALOG = "BROWSE_CATALOG"
    NEGOTIATE_PRICE = "NEGOTIATE_PRICE"
    CONFIRM_ORDER = "CONFIRM_ORDER"
    COMPLAINT = "COMPLAINT"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


class Urgency(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class PaymentMode(str, Enum):
    AUTO = "auto"
    MANUAL = "manual"


class ClassifierResult(BaseModel):
    intent: Intent
    urgency: Urgency
    reason: str


class InboundMessage(BaseModel):
    seller_id: UUID
    platform: Platform
    customer_id: str = Field(min_length=1)
    text: str = ""
    media_url: str | None = None
    customer_name: str | None = None
    timestamp: datetime


class OutboundMessage(BaseModel):
    platform: Platform
    customer_id: str
    text: str
    next_state: ConversationState


class NotificationPayload(BaseModel):
    event_type: str
    conversation_id: UUID
    seller_id: UUID
    customer_id: str
    platform: Platform
    current_state: str
    urgency: str
    last_message: str
    last_reply: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    fired_at: datetime
