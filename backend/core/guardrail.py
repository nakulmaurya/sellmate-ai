import re
from decimal import Decimal, InvalidOperation, ROUND_CEILING


_PRICE_PATTERN = re.compile(
    r"(?:₹|Rs\.?\s*|INR\s*)?"
    r"\b(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d{4,}(?:\.\d{1,2})?)\b"
    r"(?!\s*%)",
    re.IGNORECASE,
)


def find_price_violations(text: str, floor_price: Decimal) -> list[Decimal]:
    violations: list[Decimal] = []
    for match in _PRICE_PATTERN.finditer(text):
        raw = match.group(1).replace(",", "")
        try:
            price = Decimal(raw)
        except InvalidOperation:
            continue

        if price < Decimal("100"):
            continue
        if price < floor_price:
            violations.append(price)

    return violations


def enforce_floor_price(
    llm_output: str,
    floor_price: Decimal | None,
    product_name: str = "this item",
) -> str:
    if floor_price is None:
        return llm_output

    violations = find_price_violations(llm_output, floor_price)
    if not violations:
        return llm_output

    safe_floor_price = floor_price.quantize(Decimal("1"), rounding=ROUND_CEILING)
    return (
        f"I appreciate your interest! The best price I can offer for {product_name} "
        f"is ₹{safe_floor_price:,.0f}. Would you like to proceed at this price?"
    )
