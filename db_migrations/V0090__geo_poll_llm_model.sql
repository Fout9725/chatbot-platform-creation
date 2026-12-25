ALTER TABLE geo_tenants
ADD COLUMN IF NOT EXISTS poll_llm_model VARCHAR(100) NOT NULL DEFAULT 'openai/gpt-4o-mini';
