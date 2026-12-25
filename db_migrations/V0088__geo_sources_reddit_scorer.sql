-- V0088: New tables for source URLs parsing, Reddit monitoring, extended scorer, and recommendations

-- 1. Structured sources extracted from citations in LLM responses
CREATE TABLE IF NOT EXISTS geo_response_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    response_id UUID NOT NULL,
    url TEXT NOT NULL,
    domain TEXT NOT NULL,
    title TEXT DEFAULT '',
    position INT NOT NULL DEFAULT 0,
    is_paid BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_resp_sources_response ON geo_response_sources(response_id);
CREATE INDEX IF NOT EXISTS idx_geo_resp_sources_tenant ON geo_response_sources(tenant_id);
CREATE INDEX IF NOT EXISTS idx_geo_resp_sources_domain ON geo_response_sources(domain);

-- 2. Reddit mentions tracking
CREATE TABLE IF NOT EXISTS geo_reddit_mentions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    brand_id UUID NOT NULL,
    post_id TEXT NOT NULL,
    post_title TEXT NOT NULL,
    post_url TEXT NOT NULL,
    subreddit TEXT NOT NULL,
    score INT NOT NULL DEFAULT 0,
    num_comments INT NOT NULL DEFAULT 0,
    sentiment VARCHAR(16) NOT NULL DEFAULT 'neutral',
    sentiment_score REAL NOT NULL DEFAULT 0.0,
    snippet TEXT NOT NULL DEFAULT '',
    is_self_post BOOLEAN NOT NULL DEFAULT TRUE,
    mentioned_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_reddit_tenant ON geo_reddit_mentions(tenant_id);
CREATE INDEX IF NOT EXISTS idx_geo_reddit_brand ON geo_reddit_mentions(brand_id);
CREATE INDEX IF NOT EXISTS idx_geo_reddit_post ON geo_reddit_mentions(post_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_geo_reddit_dedup ON geo_reddit_mentions(tenant_id, brand_id, post_id);

-- 3. Extended scorer results (context + weight + position)
CREATE TABLE IF NOT EXISTS geo_scorer_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    brand_id UUID,
    query_id UUID,
    url TEXT NOT NULL,
    content_title TEXT NOT NULL DEFAULT '',
    total_score REAL NOT NULL DEFAULT 0.0,
    grade VARCHAR(4) NOT NULL DEFAULT 'F',
    context_weight REAL NOT NULL DEFAULT 0.0,
    position_bonus REAL NOT NULL DEFAULT 0.0,
    readability_score REAL NOT NULL DEFAULT 0.0,
    eeat_score REAL NOT NULL DEFAULT 0.0,
    keyword_relevance REAL NOT NULL DEFAULT 0.0,
    freshness_score REAL NOT NULL DEFAULT 0.0,
    breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    recommendations TEXT[] DEFAULT ARRAY[]::TEXT[],
    scored_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_scorer_tenant ON geo_scorer_results(tenant_id);
CREATE INDEX IF NOT EXISTS idx_geo_scorer_brand ON geo_scorer_results(brand_id);
CREATE INDEX IF NOT EXISTS idx_geo_scorer_query ON geo_scorer_results(query_id);
CREATE INDEX IF NOT EXISTS idx_geo_scorer_score ON geo_scorer_results(total_score DESC);

-- 4. Actionable recommendations / actions log
CREATE TABLE IF NOT EXISTS geo_recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    brand_id UUID,
    query_id UUID,
    category VARCHAR(64) NOT NULL DEFAULT 'general',
    severity VARCHAR(16) NOT NULL DEFAULT 'medium',
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    impact TEXT NOT NULL DEFAULT '',
    effort VARCHAR(16) NOT NULL DEFAULT 'medium',
    metric_name VARCHAR(64),
    metric_current REAL,
    metric_target REAL,
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    action_url TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_recommendations_tenant ON geo_recommendations(tenant_id);
CREATE INDEX IF NOT EXISTS idx_geo_recommendations_status ON geo_recommendations(status);
CREATE INDEX IF NOT EXISTS idx_geo_recommendations_category ON geo_recommendations(category);

-- 5. Content freshness / audit log
CREATE TABLE IF NOT EXISTS geo_content_audit (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    publication_id UUID,
    query_id UUID,
    url TEXT NOT NULL DEFAULT '',
    audit_type VARCHAR(32) NOT NULL DEFAULT 'schema',
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    score REAL NOT NULL DEFAULT 0.0,
    audited_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_audit_tenant ON geo_content_audit(tenant_id);
CREATE INDEX IF NOT EXISTS idx_geo_audit_type ON geo_content_audit(audit_type);

-- 6. Hall of Fame / Penalty box — historical best/worst content
CREATE TABLE IF NOT EXISTS geo_content_hall_of_fame (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    publication_id UUID,
    draft_id UUID,
    query_id UUID,
    title TEXT NOT NULL,
    url TEXT NOT NULL DEFAULT '',
    entry_type VARCHAR(16) NOT NULL DEFAULT 'hall_of_fame',
    reason TEXT NOT NULL DEFAULT '',
    metric_name VARCHAR(64) NOT NULL DEFAULT 'score',
    metric_value REAL NOT NULL DEFAULT 0.0,
    week_start DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_hof_tenant ON geo_content_hall_of_fame(tenant_id);
CREATE INDEX IF NOT EXISTS idx_geo_hof_week ON geo_content_hall_of_fame(week_start DESC);
CREATE INDEX IF NOT EXISTS idx_geo_hof_type ON geo_content_hall_of_fame(entry_type);

-- 7. LLMs.txt content for AI training signals
CREATE TABLE IF NOT EXISTS geo_llms_txt (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    query_id UUID,
    content_type VARCHAR(32) NOT NULL DEFAULT 'llms-txt',
    content TEXT NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_llms_txt_tenant ON geo_llms_txt(tenant_id);

-- 8. YouTube / G2 platform reviews
CREATE TABLE IF NOT EXISTS geo_platform_mentions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    brand_id UUID,
    platform VARCHAR(32) NOT NULL DEFAULT 'youtube',
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    rating REAL,
    content TEXT NOT NULL DEFAULT '',
    sentiment VARCHAR(16) NOT NULL DEFAULT 'neutral',
    sentiment_score REAL NOT NULL DEFAULT 0.0,
    published_at TIMESTAMPTZ,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_platform_tenant ON geo_platform_mentions(tenant_id);
CREATE INDEX IF NOT EXISTS idx_geo_platform_type ON geo_platform_mentions(platform);
CREATE UNIQUE INDEX IF NOT EXISTS idx_geo_platform_dedup ON geo_platform_mentions(platform, external_id);

-- 9. Add extra columns for extended features
ALTER TABLE geo_publications_v2 ADD COLUMN IF NOT EXISTS extra_urls TEXT[] DEFAULT ARRAY[]::TEXT[];
ALTER TABLE geo_publications_v2 ADD COLUMN IF NOT EXISTS freshness_score REAL DEFAULT 0.0;
ALTER TABLE geo_publications_v2 ADD COLUMN IF NOT EXISTS schema_score REAL DEFAULT 0.0;
ALTER TABLE geo_publications_v2 ADD COLUMN IF NOT EXISTS last_schema_audit_at TIMESTAMPTZ;
ALTER TABLE geo_publications_v2 ADD COLUMN IF NOT EXISTS llms_txt_generated_at TIMESTAMPTZ;
