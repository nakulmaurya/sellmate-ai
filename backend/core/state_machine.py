from typing import Any, Protocol

from models.schemas import ConversationState, Intent, PaymentMode, Urgency


class _ClassificationProto(Protocol):
    intent: Any
    urgency: Any


_TRANSITION_TABLE: dict[tuple[ConversationState, Intent], ConversationState] = {
    (ConversationState.IDLE, Intent.GREETING): ConversationState.GREETING,
    (ConversationState.IDLE, Intent.BROWSE_CATALOG): ConversationState.BROWSING,
    (ConversationState.GREETING, Intent.BROWSE_CATALOG): ConversationState.BROWSING,
    (ConversationState.BROWSING, Intent.BROWSE_CATALOG): ConversationState.BROWSING,
    (ConversationState.BROWSING, Intent.NEGOTIATE_PRICE): ConversationState.NEGOTIATING,
    (ConversationState.BROWSING, Intent.CONFIRM_ORDER): ConversationState.COMMITTED,
    (ConversationState.NEGOTIATING, Intent.NEGOTIATE_PRICE): ConversationState.NEGOTIATING,
    (ConversationState.NEGOTIATING, Intent.CONFIRM_ORDER): ConversationState.COMMITTED,
    (ConversationState.COMPLAINT, Intent.BROWSE_CATALOG): ConversationState.BROWSING,
}

_TERMINAL_STATES = {
    ConversationState.ESCALATED,
    ConversationState.HANDED_OFF,
    ConversationState.PAID,
    ConversationState.BLOCKED,
}


def advance_state(
    current_state: ConversationState,
    classification: _ClassificationProto,
    payment_mode: PaymentMode = PaymentMode.MANUAL,
) -> ConversationState:
    if current_state in _TERMINAL_STATES:
        return current_state

    if classification.urgency == Urgency.HIGH:
        return ConversationState.ESCALATED

    if classification.intent == Intent.COMPLAINT:
        return ConversationState.COMPLAINT

    table_result = _TRANSITION_TABLE.get((current_state, classification.intent))
    if table_result == ConversationState.COMMITTED and payment_mode == PaymentMode.MANUAL:
        return ConversationState.HANDED_OFF

    if table_result:
        return table_result

    return current_state
