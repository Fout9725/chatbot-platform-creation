CREATE TABLE IF NOT EXISTS geo_tracking_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES geo_tenants(id),
    project_id UUID REFERENCES geo_projects(id),
    brand_id UUID REFERENCES geo_brands(id),
    brand_name VARCHAR(255) NOT NULL,
    ai_platform VARCHAR(50) NOT NULL,
    query_text TEXT NOT NULL,
    mentioned BOOLEAN NOT NULL DEFAULT FALSE,
    sentiment VARCHAR(20),
    snippet TEXT,
    position INTEGER,
    response_text TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_tracking_tenant ON geo_tracking_results(tenant_id);
CREATE INDEX IF NOT EXISTS ix_tracking_brand ON geo_tracking_results(brand_id);
CREATE INDEX IF NOT EXISTS ix_tracking_platform ON geo_tracking_results(tenant_id, ai_platform);
CREATE INDEX IF NOT EXISTS ix_tracking_created ON geo_tracking_results(created_at);
