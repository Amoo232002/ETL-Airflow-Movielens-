import os
import io
import logging
import pandas as pd
import psycopg2
from sqlalchemy import create_engine, text

# ---------- PATHS ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")

MOVIES_CSV = os.path.join(DATA_DIR, "ml-32m", "movies.csv")
RATINGS_CSV = os.path.join(DATA_DIR, "ml-32m", "ratings.csv")

os.makedirs(LOG_DIR, exist_ok=True)

# ---------- DATABASE CONNECTION ----------
DB_USER = "postgres"
DB_PASSWORD = "Opebomas1234"
DB_HOST = "host.docker.internal"
DB_PORT = "5432"
DB_NAME = "engineerpro"

CONNECTION_STRING = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# ---------- LOGGING ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "load.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def load_csv_to_staging(engine, csv_path, table_name):
    logger.info(f"Reading {csv_path}...")
    df = pd.read_csv(csv_path)
    logger.info(f"Loaded {len(df)} rows from {os.path.basename(csv_path)}")

    logger.info(f"Writing to staging table '{table_name}' (replace mode)...")

    raw_conn = psycopg2.connect(
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD, host=DB_HOST, port=DB_PORT
    )
    try:
        cur = raw_conn.cursor()

        cur.execute(f'DROP TABLE IF EXISTS staging."{table_name}";')

        columns_sql = ", ".join(f'"{col}" TEXT' for col in df.columns)
        cur.execute(f'CREATE TABLE staging."{table_name}" ({columns_sql});')

        buffer = io.StringIO()
        df.to_csv(buffer, index=False, header=False)
        buffer.seek(0)

        cur.copy_expert(
            f'COPY staging."{table_name}" FROM STDIN WITH (FORMAT csv)', buffer
        )

        raw_conn.commit()
        cur.close()
    finally:
        raw_conn.close()

    logger.info(f"Finished loading '{table_name}' ({len(df)} rows).")


def ensure_staging_schema(engine):
    with engine.connect() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS staging;"))
        try:
            conn.commit()
        except AttributeError:
            pass  # older SQLAlchemy versions auto-commit DDL, no explicit commit needed
    logger.info("Confirmed 'staging' schema exists.")


if __name__ == "__main__":
    try:
        logger.info("=== Load job started ===")
        engine = create_engine(CONNECTION_STRING)

        ensure_staging_schema(engine)

        load_csv_to_staging(engine, MOVIES_CSV, "movies")
        load_csv_to_staging(engine, RATINGS_CSV, "ratings")

        logger.info("=== Load job finished successfully ===")

    except Exception as e:
        logger.error(f"Load job failed: {e}")