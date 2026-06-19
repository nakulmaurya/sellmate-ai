from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from models.schemas import InboundMessage, Platform


def test_inbound_message_accepts_instagram_customer_id() -> None:
    msg = InboundMessage(
        seller_id=uuid4(),
        platform=Platform.INSTAGRAM,
        customer_id="17841400000000000",
        text="Price?",
        timestamp=datetime.now(UTC),
    )

    assert msg.platform == Platform.INSTAGRAM
    assert msg.customer_id == "17841400000000000"


def test_inbound_message_rejects_empty_customer_id() -> None:
    with pytest.raises(ValidationError):
        InboundMessage(
            seller_id=uuid4(),
            platform=Platform.WHATSAPP,
            customer_id="",
            text="Hi",
            timestamp=datetime.now(UTC),
        )
