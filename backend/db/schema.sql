CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS sellers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    password_hash TEXT,
    wa_phone_number_id TEXT UNIQUE,
    whatsapp_number TEXT,
    ig_business_account_id TEXT UNIQUE,
    instagram_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    payment_mode TEXT NOT NULL DEFAULT 'manual'
        CHECK (payment_mode IN ('auto', 'manual')),
    n8n_webhook_url TEXT,
    upi_id TEXT,
    bank_account TEXT,
    reset_token_hash TEXT UNIQUE,
    reset_token_exp TIMESTAMPTZ,
    last_login_at TIMESTAMPTZ,
    failed_login_count SMALLINT NOT NULL DEFAULT 0,
    locked_until TIMESTAMPTZ,
    floor_price_buffer NUMERIC(5,2) NOT NULL DEFAULT 0.10,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES sellers(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    price NUMERIC(12,2) NOT NULL CHECK (price > 0),
    floor_price NUMERIC(12,2) NOT NULL CHECK (floor_price > 0),
    currency TEXT NOT NULL DEFAULT 'INR',
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    media_url TEXT,
    embedding VECTOR(384),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_floor_lte_price CHECK (floor_price <= price)
);

CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES sellers(id),
    platform TEXT NOT NULL DEFAULT 'whatsapp'
        CHECK (platform IN ('whatsapp', 'instagram')),
    customer_id TEXT NOT NULL,
    customer_phone TEXT,
    instagram_user_id TEXT,
    platform_migrated BOOLEAN NOT NULL DEFAULT FALSE,
    platform_migration_prompted BOOLEAN NOT NULL DEFAULT FALSE,
    state TEXT NOT NULL DEFAULT 'IDLE'
        CHECK (state IN (
            'IDLE','GREETING','BROWSING','NEGOTIATING','COMMITTED',
            'HANDED_OFF','PAID','COMPLAINT','ESCALATED','BLOCKED'
        )),
    urgency TEXT NOT NULL DEFAULT 'LOW'
        CHECK (urgency IN ('LOW','MEDIUM','HIGH')),
    selected_product_id UUID REFERENCES products(id),
    selected_product_name TEXT,
    agreed_price NUMERIC(12,2),
    last_customer_message TEXT,
    last_reply TEXT,
    ai_paused BOOLEAN NOT NULL DEFAULT FALSE,
    takeover_by UUID REFERENCES sellers(id),
    takeover_at TIMESTAMPTZ,
    takeover_notes TEXT,
    manual_payment_status TEXT
        CHECK (manual_payment_status IN ('PENDING','SENT','VERIFIED','FAILED')),
    locked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_conversation UNIQUE (seller_id, platform, customer_id)
);

CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'seller', 'system')),
    content TEXT NOT NULL,
    media_url TEXT,
    token_usage JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS product_images (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    seller_id UUID NOT NULL REFERENCES sellers(id),
    storage_key TEXT NOT NULL,
    url TEXT NOT NULL,
    position SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_image_position UNIQUE (product_id, position),
    CONSTRAINT chk_max_position CHECK (position BETWEEN 0 AND 4)
);

CREATE TABLE IF NOT EXISTS leads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id UUID NOT NULL REFERENCES sellers(id),
    conversation_id UUID NOT NULL REFERENCES conversations(id),
    customer_id TEXT NOT NULL,
    platform TEXT NOT NULL CHECK (platform IN ('whatsapp', 'instagram')),
    customer_phone TEXT,
    customer_name TEXT,
    product_id UUID REFERENCES products(id),
    product_name TEXT,
    estimated_value NUMERIC(12,2),
    stage TEXT NOT NULL DEFAULT 'NEW'
        CHECK (stage IN ('NEW','INTERESTED','NEGOTIATING','WON','LOST')),
    lost_reason TEXT,
    notes TEXT,
    last_activity_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_lead_conversation UNIQUE (conversation_id)
);

CREATE TABLE IF NOT EXISTS lead_stage_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    seller_id UUID NOT NULL REFERENCES sellers(id),
    from_stage TEXT,
    to_stage TEXT NOT NULL,
    changed_by UUID REFERENCES sellers(id),
    reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_lead_stage_history_lead ON lead_stage_history(lead_id, created_at DESC);

CREATE TABLE IF NOT EXISTS payment_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id),
    seller_id UUID NOT NULL REFERENCES sellers(id),
    amount NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    currency TEXT NOT NULL DEFAULT 'INR',
    method TEXT NOT NULL CHECK (method IN ('UPI','BANK_TRANSFER','CASH','LINK','OTHER')),
    reference_id TEXT,
    payment_link TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING','SENT','VERIFIED','FAILED')),
    verified_at TIMESTAMPTZ,
    verified_by UUID REFERENCES sellers(id),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS takeover_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id),
    seller_id UUID NOT NULL REFERENCES sellers(id),
    action TEXT NOT NULL CHECK (action IN (
        'TAKEOVER','RESUME','MANUAL_REPLY','PAYMENT_SENT','PAYMENT_VERIFIED'
    )),
    payload JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_sellers_active ON sellers(is_active) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_products_active ON products(seller_id, is_active)
    WHERE is_active = TRUE AND deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_conversations_seller_platform ON conversations(seller_id, platform, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_conversations_seller_id ON conversations(seller_id, id);
CREATE INDEX IF NOT EXISTS idx_conversations_ai_paused ON conversations(seller_id, ai_paused)
    WHERE ai_paused = TRUE;
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_leads_seller_stage ON leads(seller_id, stage);
CREATE INDEX IF NOT EXISTS idx_products_search ON products(seller_id, updated_at DESC)
    WHERE is_active = TRUE AND deleted_at IS NULL AND stock > 0;
CREATE INDEX IF NOT EXISTS idx_payment_records_seller ON payment_records(seller_id, status);
CREATE INDEX IF NOT EXISTS idx_takeover_logs_conv ON takeover_logs(conversation_id);

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_sellers_updated_at ON sellers;
CREATE TRIGGER trg_sellers_updated_at
    BEFORE UPDATE ON sellers
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_products_updated_at ON products;
CREATE TRIGGER trg_products_updated_at
    BEFORE UPDATE ON products
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_conversations_updated_at ON conversations;
CREATE TRIGGER trg_conversations_updated_at
    BEFORE UPDATE ON conversations
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_leads_updated_at ON leads;
CREATE TRIGGER trg_leads_updated_at
    BEFORE UPDATE ON leads
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_payment_records_updated_at ON payment_records;
CREATE TRIGGER trg_payment_records_updated_at
    BEFORE UPDATE ON payment_records
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
