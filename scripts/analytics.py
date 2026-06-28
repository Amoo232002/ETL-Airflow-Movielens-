import os
import logging
import psycopg2
import pandas as pd

# ---------- PATHS ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")

os.makedirs(DATA_DIR, exist_ok=True)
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
        logging.FileHandler(os.path.join(LOG_DIR, "analytics.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ---------- QUERIES ----------
QUERIES = {
    "top_10_movies_by_avg_rating": """
        SELECT
            dm.movie_id,
            dm.title,
            dm.release_year,
            ROUND(AVG(fr.rating), 2) AS avg_rating,
            COUNT(fr.rating_sk)      AS total_ratings
        FROM presentation.fact_ratings fr
        JOIN presentation.dim_movie dm ON dm.movie_sk = fr.movie_sk
        GROUP BY dm.movie_id, dm.title, dm.release_year
        HAVING COUNT(fr.rating_sk) >= 50
        ORDER BY avg_rating DESC
        LIMIT 10;
    """,

    "least_10_movies_by_avg_rating": """
        SELECT
            dm.movie_id,
            dm.title,
            dm.release_year,
            ROUND(AVG(fr.rating), 2) AS avg_rating,
            COUNT(fr.rating_sk)      AS total_ratings
        FROM presentation.fact_ratings fr
        JOIN presentation.dim_movie dm ON dm.movie_sk = fr.movie_sk
        GROUP BY dm.movie_id, dm.title, dm.release_year
        HAVING COUNT(fr.rating_sk) >= 50
        ORDER BY avg_rating ASC
        LIMIT 10;
    """,

    "top_5_genres_by_number_of_ratings": """
        SELECT
            dg.genre_name,
            COUNT(fr.rating_sk) AS total_ratings
        FROM presentation.fact_ratings fr
        JOIN presentation.dim_movie dm ON dm.movie_sk = fr.movie_sk
        JOIN presentation.bridge_movie_genre bmg ON bmg.movie_sk = dm.movie_sk
        JOIN presentation.dim_genre dg ON dg.genre_sk = bmg.genre_sk
        GROUP BY dg.genre_name
        ORDER BY total_ratings DESC
        LIMIT 5;
    """,

    "least_5_genres_by_number_of_ratings": """
        SELECT
            dg.genre_name,
            COUNT(fr.rating_sk) AS total_ratings
        FROM presentation.fact_ratings fr
        JOIN presentation.dim_movie dm ON dm.movie_sk = fr.movie_sk
        JOIN presentation.bridge_movie_genre bmg ON bmg.movie_sk = dm.movie_sk
        JOIN presentation.dim_genre dg ON dg.genre_sk = bmg.genre_sk
        GROUP BY dg.genre_name
        ORDER BY total_ratings ASC
        LIMIT 5;
    """
}


def run_analytics(conn):
    for query_name, sql in QUERIES.items():
        logger.info(f"Running query: {query_name}")
        df = pd.read_sql_query(sql, conn)
        output_path = os.path.join(DATA_DIR, f"{query_name}.csv")
        df.to_csv(output_path, index=False)
        logger.info(f"Saved {len(df)} rows to {output_path}")


if __name__ == "__main__":
    logger.info("=== Analytics job started ===")
    conn = None
    try:
        conn = psycopg2.connect(
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD,
            host=DB_HOST, port=DB_PORT
        )
        run_analytics(conn)
        logger.info("=== Analytics job finished successfully ===")
    except Exception as e:
        logger.error(f"Analytics job failed: {e}")
        raise
    finally:
        if conn:
            conn.close()