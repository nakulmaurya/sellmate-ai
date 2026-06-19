from models.schemas import ConversationState, Platform


_HIGH_INTENT_STATES = {
    ConversationState.NEGOTIATING,
    ConversationState.COMMITTED,
}


def should_migrate_to_whatsapp(conversation: dict, next_state: ConversationState) -> bool:
    return (
        conversation.get("platform") == Platform.INSTAGRAM.value
        and not conversation.get("platform_migrated", False)
        and not conversation.get("platform_migration_prompted", False)
        and next_state in _HIGH_INTENT_STATES
    )


def build_whatsapp_migration_prompt(seller: dict) -> str:
    whatsapp_number = seller.get("whatsapp_number") or seller.get("customer_support_phone")
    if not whatsapp_number:
        return (
            "I can reserve this for you here. To complete payment smoothly, "
            "please continue with us on WhatsApp."
        )

    return (
        "I can reserve this for you here. To complete payment smoothly, "
        f"please message us on WhatsApp: {whatsapp_number}"
    )
