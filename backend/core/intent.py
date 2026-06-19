import re

from models.schemas import ClassifierResult, Intent, Urgency


_HIGH_URGENCY_PATTERNS = re.compile(
    r"\b("
    r"fraud|scam|stolen|cheat|cheated|illegal|police|fir|consumer\s+court|"
    r"legal\s+action|harassment|violence|urgent|emergency|critical|asap|"
    r"broken|damaged|defective|never\s+received|wrong\s+item|refund\s+not\s+received"
    r")\b",
    re.IGNORECASE,
)

_MEDIUM_COMPLAINT_PATTERNS = re.compile(
    r"\b(complaint|issue|problem|delay|late|not\s+delivered|poor\s+quality)\b",
    re.IGNORECASE,
)

_PRICE_NEGOTIATION_PATTERNS = re.compile(
    r"\b(discount|best\s+price|negotiate|less|lower|cheap|deal|bargain|reduce|kam\s+karo)\b",
    re.IGNORECASE,
)

_ORDER_CONFIRM_PATTERNS = re.compile(
    r"\b(confirm\s+order|book\s+it|place\s+order|proceed\s+with\s+order|done|yes\s+please|i'?ll\s+take\s+it)\b",
    re.IGNORECASE,
)

_GREETING_PATTERNS = re.compile(r"\b(hi|hello|hey|namaste|salaam)\b", re.IGNORECASE)


def keyword_prefilter(text: str) -> ClassifierResult | None:
    if _HIGH_URGENCY_PATTERNS.search(text):
        return ClassifierResult(
            intent=Intent.COMPLAINT,
            urgency=Urgency.HIGH,
            reason="keyword_prefilter:HIGH_URGENCY",
        )

    if _MEDIUM_COMPLAINT_PATTERNS.search(text):
        return ClassifierResult(
            intent=Intent.COMPLAINT,
            urgency=Urgency.MEDIUM,
            reason="keyword_prefilter:MEDIUM_COMPLAINT",
        )

    if _PRICE_NEGOTIATION_PATTERNS.search(text):
        return ClassifierResult(
            intent=Intent.NEGOTIATE_PRICE,
            urgency=Urgency.LOW,
            reason="keyword_prefilter:NEGOTIATE_PRICE",
        )

    if _ORDER_CONFIRM_PATTERNS.search(text):
        return ClassifierResult(
            intent=Intent.CONFIRM_ORDER,
            urgency=Urgency.LOW,
            reason="keyword_prefilter:CONFIRM_ORDER",
        )

    if _GREETING_PATTERNS.search(text):
        return ClassifierResult(
            intent=Intent.GREETING,
            urgency=Urgency.LOW,
            reason="keyword_prefilter:GREETING",
        )

    return None
