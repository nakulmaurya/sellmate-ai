from uuid import UUID

from models.schemas import ConversationState, InboundMessage
from db.queries.leads import upsert_lead


STAGE_MAP: dict[ConversationState, str] = {
    ConversationState.BROWSING: "INTERESTED",
    ConversationState.NEGOTIATING: "NEGOTIATING",
    ConversationState.COMMITTED: "WON",
    ConversationState.PAID: "WON",
    ConversationState.HANDED_OFF: "NEGOTIATING",
    ConversationState.COMPLAINT: "NEGOTIATING",
    ConversationState.ESCALATED: "INTERESTED",
}


async def sync_lead_stage(
    seller_id: UUID,
    conversation_id: UUID,
    state: ConversationState,
    msg: InboundMessage,
    product_name: str | None = None,
    estimated_value: float | None = None,
) -> None:
    new_stage = STAGE_MAP.get(state.value)
    if new_stage is None:
        return
    await upsert_lead(
        seller_id=seller_id,
        conversation_id=conversation_id,
        customer_id=msg.customer_id,
        platform=msg.platform.value,
        customer_name=msg.customer_name,
        product_name=product_name,
        estimated_value=estimated_value,
        stage=new_stage,
    )
