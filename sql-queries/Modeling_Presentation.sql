-- create_dimensions_facts.sql
-- Builds dimension and fact tables from staging tables.
-- Uses surrogate keys and normalizes genres into a separate dimension.
-- Safe to re-run -- drops and recreates all tables each time.

-- ============================================
-- SCHEMA
-- ============================================

CREATE SCHEMA IF NOT EXISTS presentation;

-- ============================================
-- DROP EXISTING TABLES (in dependency order)
-- ============================================

DROP TABLE IF EXISTS presentation.fact_ratings;
DROP TABLE IF EXISTS presentation.bridge_movie_genre;
DROP TABLE IF EXISTS presentation.dim_genre;
DROP TABLE IF EXISTS presentation.dim_movie;
DROP TABLE IF EXISTS presentation.dim_user;

-- ============================================
-- DIM_USER
-- ============================================

CREATE TABLE presentation.dim_user (
    user_sk     SERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL UNIQUE
);

INSERT INTO presentation.dim_user (user_id)
SELECT DISTINCT user_id
FROM staging.ratings
ORDER BY user_id;

-- ============================================
-- DIM_MOVIE
-- ============================================

CREATE TABLE presentation.dim_movie (
    movie_sk        SERIAL PRIMARY KEY,
    movie_id        INTEGER NOT NULL UNIQUE,
    title           TEXT,
    release_year    INTEGER
);

INSERT INTO presentation.dim_movie (movie_id, title, release_year)
SELECT movie_id, title, release_year
FROM staging.movies
ORDER BY movie_id;

-- ============================================
-- DIM_GENRE
-- ============================================

CREATE TABLE presentation.dim_genre (
    genre_sk    SERIAL PRIMARY KEY,
    genre_name  TEXT NOT NULL UNIQUE
);

-- Extract every unique genre by splitting the pipe-separated genres column
INSERT INTO presentation.dim_genre (genre_name)
SELECT DISTINCT TRIM(genre) AS genre_name
FROM staging.movies,
     LATERAL unnest(string_to_array(genres, '|')) AS genre
WHERE genres IS NOT NULL AND genres <> '(no genres listed)'
ORDER BY genre_name;

-- ============================================
-- BRIDGE_MOVIE_GENRE
-- ============================================

CREATE TABLE presentation.bridge_movie_genre (
    movie_sk    INTEGER NOT NULL REFERENCES presentation.dim_movie(movie_sk),
    genre_sk    INTEGER NOT NULL REFERENCES presentation.dim_genre(genre_sk),
    PRIMARY KEY (movie_sk, genre_sk)
);

INSERT INTO presentation.bridge_movie_genre (movie_sk, genre_sk)
SELECT
    dm.movie_sk,
    dg.genre_sk
FROM staging.movies sm
JOIN presentation.dim_movie dm ON dm.movie_id = sm.movie_id
CROSS JOIN LATERAL unnest(string_to_array(sm.genres, '|')) AS g(genre_val)
JOIN presentation.dim_genre dg ON dg.genre_name = TRIM(g.genre_val)
WHERE sm.genres IS NOT NULL AND sm.genres <> '(no genres listed)';

-- ============================================
-- FACT_RATINGS
-- ============================================

CREATE TABLE presentation.fact_ratings (
    rating_sk   SERIAL PRIMARY KEY,
    user_sk     INTEGER NOT NULL REFERENCES presentation.dim_user(user_sk),
    movie_sk    INTEGER NOT NULL REFERENCES presentation.dim_movie(movie_sk),
    rating      NUMERIC(2,1) NOT NULL,
    rated_at    TIMESTAMP NOT NULL
);

INSERT INTO presentation.fact_ratings (user_sk, movie_sk, rating, rated_at)
SELECT
    du.user_sk,
    dm.movie_sk,
    sr.rating,
    sr.timestamp
FROM staging.ratings sr
JOIN presentation.dim_user  du ON du.user_id  = sr.user_id
JOIN presentation.dim_movie dm ON dm.movie_id = sr.movie_id;