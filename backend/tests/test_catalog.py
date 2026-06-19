from core.catalog import format_catalog_reply


def test_format_catalog_reply_returns_matches() -> None:
    reply = format_catalog_reply([
        {"name": "Silk Saree", "price": 4500},
        {"name": "Cotton Kurta", "price": 1200},
    ])

    assert "Silk Saree" in reply
    assert "₹4,500" in reply
    assert "Cotton Kurta" in reply


def test_format_catalog_reply_handles_empty_results() -> None:
    assert "couldn’t find" in format_catalog_reply([])
