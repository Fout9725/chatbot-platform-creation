-- V0087: Cleanup dead tables that are no longer used by backend code
-- geo_content_drafts (V0059/V0060) → replaced by geo_drafts (V0074)
-- geo_publications (V0061) → replaced by geo_publications_v2 (V0081)
-- geo_publication_checks (V0062) → replaced by geo_publication_checks_v2 (V0081)
-- geo_cron_runs (V0071) → replaced by geo_schedule_runs

DROP TABLE IF EXISTS geo_content_drafts CASCADE;
DROP TABLE IF EXISTS geo_publications CASCADE;
DROP TABLE IF EXISTS geo_publication_checks CASCADE;
DROP TABLE IF EXISTS geo_cron_runs CASCADE;
