-- Course Knowledge Search System - Part 2 tables
-- Sreeja Goske (sg9745)
-- Postgres 16 + pgvector 0.8. Run with: psql -d cks -f schema.sql
-- (drops everything first, so it can be rerun)

SET client_min_messages = warning;

-- ------------------------------------------------------------
-- Setup
-- Turns on pgvector (for the vector column and the <=> operator),
-- then drops all the old views and tables so the script can be rerun.
-- ------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS vector;

DROP VIEW  IF EXISTS course_stats, document_stats CASCADE;
DROP TABLE IF EXISTS search_record, feedback, saved, doc_topic, chunk,
                     document, embedding_model, topic, manages, course,
                     user_settings, user_phone, knowledge_manager, student,
                     app_user CASCADE;

-- ------------------------------------------------------------
-- app_user
-- One row per account, students and managers both. Called app_user
-- because user is a reserved word in Postgres. The address is split into
-- separate columns. email is a candidate key, and (user_id, role) is unique
-- so the subclass tables can reference it.
-- ------------------------------------------------------------
CREATE TABLE app_user (
    user_id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email            VARCHAR(255) NOT NULL UNIQUE,
    name             VARCHAR(100) NOT NULL,
    password_hash    VARCHAR(255) NOT NULL,
    role             VARCHAR(10)  NOT NULL CHECK (role IN ('student', 'manager')),
    building_number  VARCHAR(10),
    street           VARCHAR(100),
    city             VARCHAR(60),
    state            CHAR(2),
    zip_code         CHAR(5)      CHECK (zip_code ~ '^[0-9]{5}$'),
    registered_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT app_user_email_lower CHECK (email = lower(email)),
    UNIQUE (user_id, role)          -- target of the subclass foreign keys below
);

-- ------------------------------------------------------------
-- student / knowledge_manager
-- The two subclasses of user. Each one has the user's id as its primary key.
-- The role column is fixed by a CHECK and is part of the foreign key, so a
-- student row can only point at a user whose role is 'student' (and the same
-- for managers). That keeps the specialization disjoint.
-- ------------------------------------------------------------
CREATE TABLE student (
    user_id  INTEGER PRIMARY KEY,
    role     VARCHAR(10) NOT NULL DEFAULT 'student' CHECK (role = 'student'),
    FOREIGN KEY (user_id, role) REFERENCES app_user (user_id, role) ON DELETE CASCADE
);

CREATE TABLE knowledge_manager (
    user_id  INTEGER PRIMARY KEY,
    role     VARCHAR(10) NOT NULL DEFAULT 'manager' CHECK (role = 'manager'),
    FOREIGN KEY (user_id, role) REFERENCES app_user (user_id, role) ON DELETE CASCADE
);

-- ------------------------------------------------------------
-- user_phone
-- Phone numbers are multivalued, so each number is its own row.
-- Key is (user_id, phone_number), so the same number can't be added twice.
-- ------------------------------------------------------------
CREATE TABLE user_phone (
    user_id       INTEGER     NOT NULL REFERENCES app_user ON DELETE CASCADE,
    phone_number  VARCHAR(20) NOT NULL CHECK (phone_number ~ '^\+?[0-9 ()-]{7,20}$'),
    PRIMARY KEY (user_id, phone_number)
);

-- ------------------------------------------------------------
-- user_settings
-- Search preferences, one row per user (user_id is NOT NULL + UNIQUE).
-- Default mode is keyword/exact/hnsw, default k is 5 or 10.
-- ------------------------------------------------------------
CREATE TABLE user_settings (
    settings_id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id              INTEGER NOT NULL UNIQUE REFERENCES app_user ON DELETE CASCADE,
    default_mode         VARCHAR(10) NOT NULL DEFAULT 'exact'
                         CHECK (default_mode IN ('keyword', 'exact', 'hnsw')),
    default_k            SMALLINT NOT NULL DEFAULT 5 CHECK (default_k IN (5, 10)),
    email_notifications  BOOLEAN  NOT NULL DEFAULT FALSE
);

-- ------------------------------------------------------------
-- course
-- The courses. course_code (like CS-GY 6083) is a candidate key.
-- ------------------------------------------------------------
CREATE TABLE course (
    course_id    INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code  VARCHAR(20)  NOT NULL UNIQUE,
    title        VARCHAR(200) NOT NULL,
    description  TEXT
);

-- ------------------------------------------------------------
-- manages
-- Which manager is assigned to which course (many-to-many).
-- assigned_at is the relationship attribute.
-- ------------------------------------------------------------
CREATE TABLE manages (
    manager_id   INTEGER NOT NULL REFERENCES knowledge_manager ON DELETE CASCADE,
    course_id    INTEGER NOT NULL REFERENCES course            ON DELETE CASCADE,
    assigned_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (manager_id, course_id)
);

-- ------------------------------------------------------------
-- topic
-- Topic tags. Names are unique and stored in lower case.
-- ------------------------------------------------------------
CREATE TABLE topic (
    topic_id  INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name      VARCHAR(60) NOT NULL UNIQUE
              CHECK (name = lower(btrim(name)) AND name <> '')
);

-- ------------------------------------------------------------
-- embedding_model
-- Records which model made the embeddings (name, version, dimension)
-- and the chunking settings used. Every chunk points to one of these rows.
-- The partial unique index after the table allows only one active model.
-- ------------------------------------------------------------
CREATE TABLE embedding_model (
    model_id       INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_name     VARCHAR(100) NOT NULL,
    model_version  VARCHAR(100) NOT NULL,
    dimension      SMALLINT NOT NULL CHECK (dimension = 384),
    chunk_size     SMALLINT NOT NULL CHECK (chunk_size BETWEEN 32 AND 256),
    chunk_overlap  SMALLINT NOT NULL CHECK (chunk_overlap >= 0),
    splitter       VARCHAR(100) NOT NULL,
    is_active      BOOLEAN  NOT NULL DEFAULT FALSE,
    UNIQUE (model_name, model_version, chunk_size, chunk_overlap, splitter),
    CHECK (chunk_overlap < chunk_size)
);
CREATE UNIQUE INDEX embedding_model_one_active ON embedding_model (is_active) WHERE is_active;

-- ------------------------------------------------------------
-- document
-- Each uploaded document with its course, uploader, source and full text.
-- ingestion_status is pending/ready/failed, and a failed document has to
-- have an ingestion_error. Course and uploader use RESTRICT so you can't
-- delete a course or manager that still has documents.
-- ------------------------------------------------------------
CREATE TABLE document (
    doc_id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id         INTEGER NOT NULL REFERENCES course            ON DELETE RESTRICT,
    uploader_id       INTEGER NOT NULL REFERENCES knowledge_manager ON DELETE RESTRICT,
    title             VARCHAR(200) NOT NULL,
    doc_type          VARCHAR(20)  NOT NULL
                      CHECK (doc_type IN ('lecture_notes', 'slides', 'reading', 'faq', 'guide')),
    source_ref        VARCHAR(300) NOT NULL,
    source_text       TEXT NOT NULL,
    uploaded_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    ingestion_status  VARCHAR(10) NOT NULL DEFAULT 'pending'
                      CHECK (ingestion_status IN ('pending', 'ready', 'failed')),
    ingestion_error   TEXT,                       -- why ingestion failed
    CHECK (updated_at >= uploaded_at),
    CHECK ((ingestion_status = 'failed') = (ingestion_error IS NOT NULL))
);

-- ------------------------------------------------------------
-- chunk
-- Weak entity: the pieces of a document that get searched. Key is
-- (doc_id, chunk_no). embedding is a 384-dim vector (all-MiniLM-L6-v2),
-- char_start/char_end say where the passage sits in the document text,
-- and passage_tsv is generated automatically for keyword search.
-- ------------------------------------------------------------
CREATE TABLE chunk (
    doc_id         INTEGER  NOT NULL REFERENCES document ON DELETE CASCADE,
    chunk_no       INTEGER  NOT NULL CHECK (chunk_no >= 1),
    model_id       INTEGER  NOT NULL REFERENCES embedding_model ON DELETE RESTRICT,
    passage_text   TEXT     NOT NULL CHECK (length(btrim(passage_text)) > 0),
    embedding      vector(384) NOT NULL CHECK (vector_norm(embedding) > 0),
    section_label  VARCHAR(200),
    char_start     INTEGER  NOT NULL CHECK (char_start >= 0),
    char_end       INTEGER  NOT NULL,
    passage_tsv    tsvector GENERATED ALWAYS AS (to_tsvector('english', passage_text)) STORED,
    PRIMARY KEY (doc_id, chunk_no),
    CHECK (char_end > char_start)
);

-- ------------------------------------------------------------
-- doc_topic
-- Links documents to topics (many-to-many). Deleting a document or a
-- topic removes the link only.
-- ------------------------------------------------------------
CREATE TABLE doc_topic (
    doc_id    INTEGER NOT NULL REFERENCES document ON DELETE CASCADE,
    topic_id  INTEGER NOT NULL REFERENCES topic    ON DELETE CASCADE,
    PRIMARY KEY (doc_id, topic_id)
);

-- ------------------------------------------------------------
-- saved
-- Documents a student saved. The key (student_id, doc_id) means a student
-- can only save a document once.
-- ------------------------------------------------------------
CREATE TABLE saved (
    student_id  INTEGER NOT NULL REFERENCES student  ON DELETE CASCADE,
    doc_id      INTEGER NOT NULL REFERENCES document ON DELETE CASCADE,
    saved_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, doc_id)
);

-- ------------------------------------------------------------
-- feedback
-- A student's rating (1-5) and comment for a document. Same key as
-- saved, so each student has one current feedback per document.
-- ------------------------------------------------------------
CREATE TABLE feedback (
    student_id  INTEGER  NOT NULL REFERENCES student  ON DELETE CASCADE,
    doc_id      INTEGER  NOT NULL REFERENCES document ON DELETE CASCADE,
    rating      SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment     VARCHAR(1000),
    given_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, doc_id)
);

-- ------------------------------------------------------------
-- search_record
-- One row per search a user runs: query, mode, k, filters, how many results
-- came back, and timing (embedding time and database time kept separate).
-- Filters are stored as text, not foreign keys, so old searches still make
-- sense after a course or topic is deleted.
-- ------------------------------------------------------------
CREATE TABLE search_record (
    search_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id        INTEGER NOT NULL REFERENCES app_user ON DELETE CASCADE,
    query_text     VARCHAR(1000) NOT NULL CHECK (length(btrim(query_text)) > 0),
    searched_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    search_mode    VARCHAR(10) NOT NULL CHECK (search_mode IN ('keyword', 'exact', 'hnsw')),
    k              SMALLINT NOT NULL CHECK (k IN (5, 10)),
    course_filter  VARCHAR(20),
    topic_filter   VARCHAR(60),
    result_count   SMALLINT NOT NULL CHECK (result_count BETWEEN 0 AND k),
    embed_ms       NUMERIC(10,3) CHECK (embed_ms >= 0),      -- null for keyword search
    retrieval_ms   NUMERIC(10,3) NOT NULL CHECK (retrieval_ms >= 0)
);

-- ------------------------------------------------------------
-- document_stats (view)
-- Derived attributes for each document: number of chunks, average rating
-- and number of feedback records. Computed when queried, never stored.
-- ------------------------------------------------------------
CREATE VIEW document_stats AS
SELECT d.doc_id,
       (SELECT count(*) FROM chunk c WHERE c.doc_id = d.doc_id)             AS chunk_count,
       (SELECT round(avg(f.rating), 2) FROM feedback f WHERE f.doc_id = d.doc_id) AS avg_rating,
       (SELECT count(*) FROM feedback f WHERE f.doc_id = d.doc_id)          AS feedback_count
FROM document d;

-- ------------------------------------------------------------
-- course_stats (view)
-- Per course: number of documents, number of ready documents and number
-- of chunks. Uses subqueries so the counts don't get multiplied by joins.
-- ------------------------------------------------------------
CREATE VIEW course_stats AS
SELECT co.course_id,
       co.course_code,
       (SELECT count(*) FROM document d WHERE d.course_id = co.course_id)   AS document_count,
       (SELECT count(*) FROM document d
         WHERE d.course_id = co.course_id AND d.ingestion_status = 'ready') AS ready_document_count,
       (SELECT count(*) FROM chunk c JOIN document d ON d.doc_id = c.doc_id
         WHERE d.course_id = co.course_id)                                  AS chunk_count
FROM course co;

-- ------------------------------------------------------------
-- Indexes
-- Primary keys and UNIQUE columns already have indexes. These cover the
-- other join and filter columns: document by course/status and uploader,
-- topic lookups, assignments, saves/feedback by document, chunks by model,
-- and a user's searches by time.
-- ------------------------------------------------------------
CREATE INDEX document_course_status_idx ON document (course_id, ingestion_status);
CREATE INDEX document_uploader_idx      ON document (uploader_id);
CREATE INDEX doc_topic_topic_idx        ON doc_topic (topic_id);
CREATE INDEX manages_course_idx         ON manages (course_id);
CREATE INDEX saved_doc_idx              ON saved (doc_id);
CREATE INDEX feedback_doc_idx           ON feedback (doc_id);
CREATE INDEX chunk_model_idx            ON chunk (model_id);
CREATE INDEX search_record_user_time_idx ON search_record (user_id, searched_at DESC);

-- ------------------------------------------------------------
-- HNSW index
-- Approximate nearest-neighbour index on the embeddings using cosine
-- distance. Used for the HNSW search mode; exact search never uses it.
-- ------------------------------------------------------------
CREATE INDEX chunk_embedding_hnsw ON chunk
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- ------------------------------------------------------------
-- Full-text index
-- GIN index on passage_tsv for the keyword search mode.
-- ------------------------------------------------------------
CREATE INDEX chunk_tsv_gin ON chunk USING gin (passage_tsv);
