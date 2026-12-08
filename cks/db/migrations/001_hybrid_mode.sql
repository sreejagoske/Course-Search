-- Migration 001 (Part 3, optional hybrid-search extension)
-- Part 2 allowed only three search methods. The hybrid extension adds a fourth value,
-- 'hybrid', to the two columns that store a method name. No data changes: every existing
-- row already satisfies the wider constraint. Re-running this file is safe.
BEGIN;
ALTER TABLE search_record DROP CONSTRAINT IF EXISTS search_record_search_mode_check;
ALTER TABLE search_record ADD  CONSTRAINT search_record_search_mode_check
      CHECK (search_mode IN ('keyword', 'exact', 'hnsw', 'hybrid'));
ALTER TABLE user_settings DROP CONSTRAINT IF EXISTS user_settings_default_mode_check;
ALTER TABLE user_settings ADD  CONSTRAINT user_settings_default_mode_check
      CHECK (default_mode IN ('keyword', 'exact', 'hnsw', 'hybrid'));
COMMIT;
