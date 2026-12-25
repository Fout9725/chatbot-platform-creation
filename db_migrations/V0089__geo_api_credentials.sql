-- V0089: API credentials per-tenant для Reddit, YouTube и внешних платформ
ALTER TABLE geo_tenants
  ADD COLUMN IF NOT EXISTS reddit_client_id     VARCHAR(255) DEFAULT '',
  ADD COLUMN IF NOT EXISTS reddit_client_secret VARCHAR(512) DEFAULT '',
  ADD COLUMN IF NOT EXISTS youtube_api_key      VARCHAR(255) DEFAULT '';
