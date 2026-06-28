import os
import logging
import psycopg2

# ---------- PATHS ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")

os.makedirs(LOG_DIR, exist_ok=True)

# ---------- DATABASE CONNECTION ----------
DB_USER = "postgres"
DB_PASSWORD = "Opebomas1234"
DB_HOST = "host.docker.internal"
DB_PORT = "5432"
DB_NAME = "engineerpro"

# ---------- LOGGING ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "quality_check.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def get_connection():
    return psycopg2.connect(
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD,
        host=DB_HOST, port=DB_PORT
    )


def run_check(cur, description, query, expect_zero=True):
    """
    Run a single quality check.
    expect_zero=True  → query should return 0 (e.g. null count, duplicate count).
    expect_zero=False → query should return > 0 (e.g. row count must exist).
    Raises an exception if the check fails.
    """
    cur.execute(query)
    result = cur.fetchone()[0]

    if expect_zero and result != 0:
        logger.error(f"FAILED — {description}: found {result} offending rows")
        raise ValueError(f"Quality check failed: {description} ({result} rows)")
    elif not expect_zero and result == 0:
        logger.error(f"FAILED — {description}: returned 0 rows")
        raise ValueError(f"Quality check failed: {description} (0 rows)")
    else:
        logger.info(f"PASSED — {description}: {result}")


def run_movies_checks(cur):
    logger.info("--- Running checks on staging.movies ---")

    run_check(cur,
        "movies table has rows",
        "SELECT COUNT(*) FROM staging.movies",
        expect_zero=False
    )
    run_check(cur,
        "no null movie_id",
        "SELECT COUNT(*) FROM staging.movies WHERE movie_id IS NULL"
    )
    run_check(cur,
        "no duplicate movie_id",
        """
        SELECT COUNT(*) FROM (
            SELECT movie_id FROM staging.movies
            GROUP BY movie_id HAVING COUNT(*) > 1
        ) dupes
        """
    )


def run_ratings_checks(cur):
    logger.info("--- Running checks on staging.ratings ---")

    run_check(cur,
        "ratings table has rows",
        "SELECT COUNT(*) FROM staging.ratings",
        expect_zero=False
    )
    run_check(cur,
        "no null user_id",
        "SELECT COUNT(*) FROM staging.ratings WHERE user_id IS NULL"
    )
    run_check(cur,
        "no null movie_id",
        "SELECT COUNT(*) FROM staging.ratings WHERE movie_id IS NULL"
    )
    run_check(cur,
        "no null timestamp",
        "SELECT COUNT(*) FROM staging.ratings WHERE timestamp IS NULL"
    )
    run_check(cur,
        "no future-dated timestamps",
        "SELECT COUNT(*) FROM staging.ratings WHERE timestamp > NOW()"
    )
    run_check(cur,
        "all rated movie_ids exist in staging.movies (referential integrity)",
        """
        SELECT COUNT(*) FROM staging.ratings r
        WHERE NOT EXISTS (
            SELECT 1 FROM staging.movies m
            WHERE m.movie_id = r.movie_id
        )
        """
    )


if __name__ == "__main__":
    logger.info("=== Quality check job started ===")
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()

        run_movies_checks(cur)
        run_ratings_checks(cur)

        cur.close()
        logger.info("=== All quality checks passed ===")

    except ValueError as e:
        logger.error(f"Pipeline stopped: {e}")
        raise

    except Exception as e:
        logger.error(f"Quality check job failed unexpectedly: {e}")
        raise

    finally:
        if conn:
            conn.close()