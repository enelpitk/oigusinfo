-- Valikuline; vajab contrib-laiendeid (Railway Postgres'is olemas).
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
ALTER TABLE act_version DROP CONSTRAINT IF EXISTS act_version_no_overlap;
ALTER TABLE act_version ADD CONSTRAINT act_version_no_overlap
    EXCLUDE USING gist (act_id WITH =, validity WITH &&);
CREATE INDEX IF NOT EXISTS act_title_trgm ON act USING gin (title gin_trgm_ops);
CREATE INDEX IF NOT EXISTS provision_trgm ON provision USING gin (body_text gin_trgm_ops);
