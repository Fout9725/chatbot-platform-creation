CREATE TABLE IF NOT EXISTS qualifier_vk_users (
    vk_user_id BIGINT PRIMARY KEY,
    username VARCHAR(255),
    first_name VARCHAR(255),
    utm_source VARCHAR(255),
    current_state VARCHAR(50) DEFAULT 'start',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_active_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS qualifier_vk_answers (
    id SERIAL PRIMARY KEY,
    vk_user_id BIGINT NOT NULL REFERENCES qualifier_vk_users(vk_user_id) ON DELETE CASCADE,
    niche TEXT,
    pain TEXT,
    automation_level VARCHAR(50),
    sales_channel VARCHAR(50),
    completed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS qualifier_vk_leads (
    id SERIAL PRIMARY KEY,
    vk_user_id BIGINT NOT NULL REFERENCES qualifier_vk_users(vk_user_id) ON DELETE CASCADE,
    contact_name VARCHAR(255),
    contact_phone VARCHAR(50),
    contact_telegram VARCHAR(255),
    preferred_format VARCHAR(50),
    preferred_time VARCHAR(50),
    status VARCHAR(20) DEFAULT 'new',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS qualifier_vk_processed_updates (
    update_id BIGINT PRIMARY KEY,
    processed_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_qualifier_vk_answers_user
    ON qualifier_vk_answers(vk_user_id);

CREATE INDEX IF NOT EXISTS idx_qualifier_vk_leads_user
    ON qualifier_vk_leads(vk_user_id);
