-- clean_staging.sql
-- Cleans and type-corrects staging.movies and staging.ratings IN PLACE.
-- Fully idempotent — safe to run multiple times without errors.
-- No dimensional modeling here — that happens in a later step.

-- ============================================
-- STAGING.MOVIES
-- ============================================

-- Add release_year column if it does not exist yet.
ALTER TABLE staging.movies ADD COLUMN IF NOT EXISTS release_year INTEGER;

-- Populate release_year only for rows where it is still null.
UPDATE staging.movies
SET release_year = NULLIF(
    substring(title FROM '\((\d{4})\)\s*$'),
    ''
)::INTEGER
WHERE release_year IS NULL;

-- Strip the (YYYY) from title only where the year pattern still exists.
UPDATE staging.movies
SET title = TRIM(regexp_replace(title, '\s*\(\d{4}\)\s*$', ''))
WHERE title ~ '\(\d{4}\)\s*$';

-- Cast movieId to INTEGER if it is still TEXT.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'staging' AND table_name = 'movies'
        AND column_name = 'movieId' AND data_type = 'text'
    ) THEN
        ALTER TABLE staging.movies
            ALTER COLUMN "movieId" TYPE INTEGER USING "movieId"::INTEGER;
    END IF;
END $$;

-- Rename movieId to movie_id if it has not been renamed yet.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'staging' AND table_name = 'movies'
        AND column_name = 'movieId'
    ) THEN
        ALTER TABLE staging.movies RENAME COLUMN "movieId" TO movie_id;
    END IF;
END $$;

-- Remove exact duplicate rows.
DELETE FROM staging.movies a
USING staging.movies b
WHERE a.ctid < b.ctid
  AND a.movie_id = b.movie_id;

-- ============================================
-- STAGING.RATINGS
-- ============================================

-- Cast userId to INTEGER if it is still TEXT.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'staging' AND table_name = 'ratings'
        AND column_name = 'userId' AND data_type = 'text'
    ) THEN
        ALTER TABLE staging.ratings
            ALTER COLUMN "userId" TYPE INTEGER USING "userId"::INTEGER;
    END IF;
END $$;

-- Cast movieId to INTEGER if it is still TEXT.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'staging' AND table_name = 'ratings'
        AND column_name = 'movieId' AND data_type = 'text'
    ) THEN
        ALTER TABLE staging.ratings
            ALTER COLUMN "movieId" TYPE INTEGER USING "movieId"::INTEGER;
    END IF;
END $$;

-- Cast rating to NUMERIC if it is still TEXT.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'staging' AND table_name = 'ratings'
        AND column_name = 'rating' AND data_type = 'text'
    ) THEN
        ALTER TABLE staging.ratings
            ALTER COLUMN rating TYPE NUMERIC(2,1) USING rating::NUMERIC(2,1);
    END IF;
END $$;

-- Convert Unix epoch timestamp to proper TIMESTAMP.
-- Strategy: rename raw text column, add proper typed column, populate, drop raw.
-- This avoids the naming conflict where ADD COLUMN IF NOT EXISTS creates an empty
-- TIMESTAMP column before the conversion logic runs, causing all values to be NULL.
DO $$
BEGIN
    -- Only run if the raw unix timestamp column still exists as TEXT
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'staging' AND table_name = 'ratings'
        AND column_name = 'timestamp' AND data_type = 'text'
    ) THEN
        -- Step 1: rename raw column to a temp name to free up 'timestamp'
        ALTER TABLE staging.ratings RENAME COLUMN "timestamp" TO unix_ts_raw;
        -- Step 2: add the properly typed column
        ALTER TABLE staging.ratings ADD COLUMN timestamp TIMESTAMP;
        -- Step 3: convert and populate
        UPDATE staging.ratings
        SET timestamp = TO_TIMESTAMP(unix_ts_raw::BIGINT);
        -- Step 4: drop the raw column now that conversion is done
        ALTER TABLE staging.ratings DROP COLUMN unix_ts_raw;
    END IF;
END $$;

-- Remove any ratings outside the valid 0.5-5.0 range.
-- DELETE FROM staging.ratings
-- WHERE rating < 0.5 OR rating > 5.0;

-- Rename userId to user_id if it has not been renamed yet.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'staging' AND table_name = 'ratings'
        AND column_name = 'userId'
    ) THEN
        ALTER TABLE staging.ratings RENAME COLUMN "userId" TO user_id;
    END IF;
END $$;

-- Rename movieId to movie_id if it has not been renamed yet.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'staging' AND table_name = 'ratings'
        AND column_name = 'movieId'
    ) THEN
        ALTER TABLE staging.ratings RENAME COLUMN "movieId" TO movie_id;
    END IF;
END $$;

-- Remove exact duplicate rating rows.
DELETE FROM staging.ratings a
USING staging.ratings b
WHERE a.ctid < b.ctid
  AND a.user_id = b.user_id
  AND a.movie_id = b.movie_id
  AND a.timestamp = b.timestamp;