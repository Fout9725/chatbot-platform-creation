-- Таблица VK пользователей бота Нейрофотосессия (отдельная от Telegram)
CREATE TABLE IF NOT EXISTS neurophoto_vk_users (
    vk_user_id BIGINT PRIMARY KEY,
    username VARCHAR(255),
    first_name VARCHAR(255),
    free_generations INTEGER DEFAULT 10,
    paid_generations INTEGER DEFAULT 0,
    total_used INTEGER DEFAULT 0,
    preferred_model TEXT DEFAULT 'google/gemini-2.5-flash-image-preview:free',
    session_state VARCHAR(50),
    session_photo_url TEXT,
    session_media_group VARCHAR(100),
    original_photo_url TEXT,
    session_updated_at TIMESTAMP,
    last_generation_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Индексы
CREATE INDEX IF NOT EXISTS idx_neurophoto_vk_users_username ON neurophoto_vk_users(username);
CREATE INDEX IF NOT EXISTS idx_neurophoto_vk_users_session ON neurophoto_vk_users(vk_user_id, session_state);

-- Таблица генераций для VK пользователей
CREATE TABLE IF NOT EXISTS neurophoto_vk_generations (
    id SERIAL PRIMARY KEY,
    vk_user_id BIGINT NOT NULL REFERENCES neurophoto_vk_users(vk_user_id),
    prompt TEXT NOT NULL,
    model TEXT NOT NULL,
    image_url TEXT NOT NULL,
    is_paid BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_neurophoto_vk_generations_user ON neurophoto_vk_generations(vk_user_id);
CREATE INDEX IF NOT EXISTS idx_neurophoto_vk_generations_created ON neurophoto_vk_generations(created_at);

-- Альбомы для VK
CREATE TABLE IF NOT EXISTS neurophoto_vk_album_photos (
    id SERIAL PRIMARY KEY,
    vk_user_id BIGINT NOT NULL,
    media_group_id VARCHAR(100) NOT NULL,
    photo_url TEXT NOT NULL,
    photo_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_vk_album_photos_group ON neurophoto_vk_album_photos (vk_user_id, media_group_id);
