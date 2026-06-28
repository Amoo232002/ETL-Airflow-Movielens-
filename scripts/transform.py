import os
import logging
import psycopg2

# ---------- PATHS ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

SQL_PATH = os.path.join(PROJECT_ROOT, "sql-queries", "Clean_Staging.sql")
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
        logging.FileHandler(os.path.join(LOG_DIR, "transform.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def run_cleaning_script():
    logger.info(f"Reading SQL script: {SQL_PATH}")
    with open(SQL_PATH, "r") as f:
        sql_script = f.read()

    logger.info("Connecting to database...")
    conn = psycopg2.connect(
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD, host=DB_HOST, port=DB_PORT
    )
    try:
        cur = conn.cursor()
        logger.info("Executing cleaning/transform SQL...")
        cur.execute(sql_script)
        conn.commit()
        cur.close()
        logger.info("Cleaning/transform SQL executed successfully.")
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        logger.info("=== Transform job started ===")
        run_cleaning_script()
        logger.info("=== Transform job finished successfully ===")
    except Exception as e:
        logger.error(f"Transform job failed: {e}")