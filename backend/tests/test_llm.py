from core.llm import LLMResult, _fallback, llm_classify_and_reply


def test_fallback_returns_reply_for_all_states() -> None:
    for state in ("IDLE", "GREETING", "BROWSING", "NEGOTIATING",
                  "COMMITTED", "COMPLAINT", "HANDED_OFF", "ESCALATED", "PAID"):
        result = _fallback("some text", state)
        assert isinstance(result, LLMResult)
        assert result.reply
        assert result.intent.value
        assert result.urgency.value
        assert result.extracted_product is None
        assert result.extracted_price is None


async def test_llm_classify_falls_back_when_no_api_key(monkeypatch) -> None:
    monkeypatch.setattr("core.llm.settings.google_api_key", None)
    result = await llm_classify_and_reply(
        text="hello",
        state="GREETING",
        catalog_products=[],
        seller_name="Test Seller",
    )
    assert isinstance(result, LLMResult)
    assert result.reply
