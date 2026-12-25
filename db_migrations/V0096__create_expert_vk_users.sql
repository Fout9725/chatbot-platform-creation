CREATE TABLE IF NOT EXISTS expert_vk_users (
    vk_user_id BIGINT PRIMARY KEY,
    username VARCHAR(255),
    first_name VARCHAR(255),
    payment_status VARCHAR(20) DEFAULT 'unpaid'
        CHECK (payment_status IN ('unpaid', 'pay', 'paid')),
    status VARCHAR(20) DEFAULT 'new'
        CHECK (status IN ('new', 'completed', 'finished', 'generating')),
    question_step INTEGER DEFAULT 0,
    generations_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS expert_vk_answers (
    id SERIAL PRIMARY KEY,
    vk_user_id BIGINT NOT NULL REFERENCES expert_vk_users(vk_user_id) ON DELETE CASCADE,
    question_number INTEGER NOT NULL,
    question_text TEXT,
    answer TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(vk_user_id, question_number)
);

CREATE TABLE IF NOT EXISTS expert_vk_processed_updates (
    update_id BIGINT PRIMARY KEY,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_expert_vk_answers_user
    ON expert_vk_answers(vk_user_id);
