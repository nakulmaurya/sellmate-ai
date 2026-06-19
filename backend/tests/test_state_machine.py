from core.state_machine import advance_state
from models.schemas import ClassifierResult, ConversationState, Intent, PaymentMode, Urgency


def _classification(intent: Intent, urgency: Urgency = Urgency.LOW) -> ClassifierResult:
    return ClassifierResult(intent=intent, urgency=urgency, reason="test")


def test_high_urgency_always_escalates() -> None:
    next_state = advance_state(
        ConversationState.BROWSING,
        _classification(Intent.BROWSE_CATALOG, Urgency.HIGH),
    )

    assert next_state == ConversationState.ESCALATED


def test_manual_payment_mode_hands_off_after_confirm_order() -> None:
    next_state = advance_state(
        ConversationState.NEGOTIATING,
        _classification(Intent.CONFIRM_ORDER),
        payment_mode=PaymentMode.MANUAL,
    )

    assert next_state == ConversationState.HANDED_OFF


def test_auto_payment_mode_stays_committed_after_confirm_order() -> None:
    next_state = advance_state(
        ConversationState.NEGOTIATING,
        _classification(Intent.CONFIRM_ORDER),
        payment_mode=PaymentMode.AUTO,
    )

    assert next_state == ConversationState.COMMITTED


def test_invalid_transition_stays_in_current_state() -> None:
    next_state = advance_state(
        ConversationState.IDLE,
        _classification(Intent.NEGOTIATE_PRICE),
    )

    assert next_state == ConversationState.IDLE


def test_terminal_state_does_not_downgrade_to_complaint() -> None:
    next_state = advance_state(
        ConversationState.ESCALATED,
        _classification(Intent.COMPLAINT, Urgency.MEDIUM),
    )

    assert next_state == ConversationState.ESCALATED
