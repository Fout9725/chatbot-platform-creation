-- Таблица конфигурации администратора бота Нейрофотосессия
CREATE TABLE IF NOT EXISTS neurophoto_admin_config (
    key VARCHAR(100) PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Пароль администратора (SHA256 хеш + plaintext для восстановления)
INSERT INTO neurophoto_admin_config (key, value) VALUES
    ('admin_password_hash', '67768a60073c40c83a2f8837eb6743d14c09661d95857024f1ecb2a1b69caff0'),
    ('admin_password_plain', 'vovan.ru97')
ON CONFLICT (key) DO NOTHING;
