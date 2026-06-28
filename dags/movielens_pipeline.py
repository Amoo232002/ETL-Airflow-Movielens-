import sys
import logging
from datetime import datetime, timedelta
from sqlalchemy import create_engine

from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator

# Add scripts folder to Python path so imports work inside the container
sys.path.insert(0, "/opt/airflow/scripts")

# Import functions directly from each pipeline script
from extract import download_zip, unzip_file
from load import ensure_staging_schema, load_csv_to_staging
from transform import run_cleaning_script
from quality_check import get_connection, run_movies_checks, run_ratings_checks
from model import run_modeling_script
from analytics import run_analytics

# Airflow's own logger — works correctly inside tasks
logger = logging.getLogger(__name__)

# ---------- CONNECTION CONFIG ----------
DB_USER = "postgres"
DB_PASSWORD = "Opebomas1234"
DB_HOST = "host.docker.internal"
DB_PORT = "5432"
DB_NAME = "engineerpro"
CONNECTION_STRING = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"


# ---------- TASK FUNCTIONS ----------

def task_extract():
    logger.info("=== Extract task started ===")
    download_zip()
    unzip_file()
    logger.info("=== Extract task finished ===")


def task_load():
    logger.info("=== Load task started ===")
    engine = create_engine(CONNECTION_STRING)
    ensure_staging_schema(engine)
    load_csv_to_staging(engine, "/opt/airflow/data/ml-32m/movies.csv", "movies")
    load_csv_to_staging(engine, "/opt/airflow/data/ml-32m/ratings.csv", "ratings")
    logger.info("=== Load task finished ===")


def task_transform():
    logger.info("=== Transform task started ===")
    run_cleaning_script()
    logger.info("=== Transform task finished ===")


def task_quality_check():
    logger.info("=== Quality check task started ===")
    conn = get_connection()
    try:
        cur = conn.cursor()
        run_movies_checks(cur)
        run_ratings_checks(cur)
        cur.close()
        logger.info("=== All quality checks passed ===")
    finally:
        conn.close()


def task_model():
    logger.info("=== Model task started ===")
    run_modeling_script()
    logger.info("=== Model task finished ===")


def task_analytics():
    logger.info("=== Analytics task started ===")
    import psycopg2
    conn = psycopg2.connect(
        dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD,
        host=DB_HOST, port=DB_PORT
    )
    try:
        run_analytics(conn)
        logger.info("=== Analytics task finished ===")
    finally:
        conn.close()


# ---------- DAG DEFINITION ----------

default_args = {
    "owner": "engineerpro",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="movielens_pipeline",
    description="End-to-end MovieLens ELT pipeline: extract, load, transform, quality check, model, analytics",
    schedule="@daily",
    start_date=datetime(2026, 6, 27),
    catchup=False,
    default_args=default_args,
    tags=["movielens", "elt", "pipeline"],
) as dag:

    extract = PythonOperator(
        task_id="extract",
        python_callable=task_extract,
    )

    load = PythonOperator(
        task_id="load",
        python_callable=task_load,
    )

    transform = PythonOperator(
        task_id="transform",
        python_callable=task_transform,
    )

    quality_check = PythonOperator(
        task_id="quality_check",
        python_callable=task_quality_check,
    )

    model = PythonOperator(
        task_id="model",
        python_callable=task_model,
    )

    analytics = PythonOperator(
        task_id="analytics",
        python_callable=task_analytics,
    )

    extract >> load >> transform >> quality_check >> model >> analytics