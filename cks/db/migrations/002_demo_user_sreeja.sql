-- Demo account for Sreeja Goske (student), used in the demo video.
-- Password: password123 (same scrypt hash format as the Part 2 demo users).
BEGIN;
WITH u AS (
    INSERT INTO app_user (email, name, password_hash, role, building_number, street, city, state, zip_code, registered_at)
    VALUES ('sreeja.goske@cks.edu', 'Sreeja Goske',
            (SELECT password_hash FROM app_user WHERE email = 'priya.raman@cks.edu'),
            'student', NULL, 'Upper East Side', 'Manhattan', 'NY', '10021', '2026-08-05 14:00:00+00')
    RETURNING user_id),
s  AS (INSERT INTO student (user_id, role) SELECT user_id, 'student' FROM u RETURNING user_id),
st AS (INSERT INTO user_settings (user_id, default_mode, default_k) SELECT user_id, 'exact', 10 FROM s RETURNING user_id),
sv AS (INSERT INTO saved (student_id, doc_id, saved_at)
       SELECT user_id, d, t::timestamptz FROM st,
              (VALUES (5, '2026-10-12 14:00:00+00'), (14, '2026-10-12 15:00:00+00')) v(d, t) RETURNING student_id)
INSERT INTO search_record (user_id, query_text, searched_at, search_mode, k, course_filter, topic_filter,
                           result_count, embed_ms, retrieval_ms)
SELECT DISTINCT ON (q) sv.student_id, q, t::timestamptz, m, k, c, NULL, r, e, rt
FROM sv, (VALUES ('what is a natural join', '2026-11-09 14:00:00+00', 'exact', 5, 'CS-GY 6083', 5, 4.1, 1.3),
                 ('dijkstra binary heap', '2026-11-09 15:00:00+00', 'keyword', 5, NULL, 1, NULL::numeric, 0.9),
                 ('when is a schedule serializable', '2026-11-09 16:00:00+00', 'hnsw', 10, NULL, 10, 3.9, 0.8))
     v(q, t, m, k, c, r, e, rt);
COMMIT;
