from models.schemas import Intent, Urgency
from core.intent import keyword_prefilter


def test_high_urgency_short_circuits_to_complaint() -> None:
    result = keyword_prefilter("This is fraud, I will go to police")

    assert result is not None
    assert result.intent == Intent.COMPLAINT
    assert result.urgency == Urgency.HIGH


def test_negotiation_keyword_is_detected() -> None:
    result = keyword_prefilter("Can you give best price?")

    assert result is not None
    assert result.intent == Intent.NEGOTIATE_PRICE
    assert result.urgency == Urgency.LOW


def test_confirm_discount_is_not_order_confirmation() -> None:
    result = keyword_prefilter("Can you confirm discount?")

    assert result is not None
    assert result.intent == Intent.NEGOTIATE_PRICE



