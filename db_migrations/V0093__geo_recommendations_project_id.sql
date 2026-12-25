ALTER TABLE geo_recommendations ADD COLUMN IF NOT EXISTS project_id UUID REFERENCES geo_projects(id);
CREATE INDEX IF NOT EXISTS idx_geo_recs_project ON geo_recommendations(project_id);

-- backfill existing recommendations to the project's brands/queries
UPDATE geo_recommendations SET project_id = (
    SELECT id FROM geo_projects
    WHERE tenant_id = geo_recommendations.tenant_id
    ORDER BY is_default DESC, created_at ASC
    LIMIT 1
) WHERE project_id IS NULL;
