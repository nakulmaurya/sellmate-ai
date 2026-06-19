from core.platform_migration import (
    build_whatsapp_migration_prompt,
    should_migrate_to_whatsapp,
)
from models.schemas import ConversationState


def test_instagram_negotiation_should_prompt_whatsapp_migration() -> None:
    conversation = {"platform": "instagram", "platform_migrated": False}

    assert should_migrate_to_whatsapp(conversation, ConversationState.NEGOTIATING)


def test_whatsapp_conversation_does_not_prompt_migration() -> None:
    conversation = {"platform": "whatsapp", "platform_migrated": False}

    assert not should_migrate_to_whatsapp(conversation, ConversationState.NEGOTIATING)


def test_already_migrated_instagram_conversation_does_not_prompt_again() -> None:
    conversation = {"platform": "instagram", "platform_migrated": True}

    assert not should_migrate_to_whatsapp(conversation, ConversationState.COMMITTED)


def test_already_prompted_instagram_conversation_does_not_prompt_again() -> None:
    conversation = {
        "platform": "instagram",
        "platform_migrated": False,
        "platform_migration_prompted": True,
    }

    assert not should_migrate_to_whatsapp(conversation, ConversationState.NEGOTIATING)


def test_migration_prompt_uses_seller_whatsapp_number() -> None:
    prompt = build_whatsapp_migration_prompt({"whatsapp_number": "+919999999999"})

    assert "+919999999999" in prompt
    assert "WhatsApp" in prompt
