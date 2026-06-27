import os
import logging
import zipfile
import requests

# Folders are created relative to this script's own location,
# so it works no matter where you run it from
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")
ZIP_PATH = os.path.join(DATA_DIR, "ml-32m.zip")

DATA_URL = "https://files.grouplens.org/datasets/movielens/ml-32m.zip"

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "extract.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def download_zip(max_retries=5):
    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Downloading zip file... (attempt {attempt}/{max_retries})")
            response = requests.get(DATA_URL, stream=True, timeout=180)
            response.raise_for_status()

            total = int(response.headers.get("content-length", 0))
            downloaded = 0

            with open(ZIP_PATH, "wb") as f:
                for chunk in response.iter_content(chunk_size=512 * 1024):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        percent = downloaded / total * 100
                        logger.info(f"Downloaded {downloaded // (1024*1024)} MB / {total // (1024*1024)} MB ({percent:.1f}%)")

            logger.info("Download complete.")
            return

        except requests.exceptions.RequestException as e:
            logger.error(f"Attempt {attempt} failed: {e}")
            if attempt == max_retries:
                raise
            logger.info("Retrying...")


def unzip_file():
    logger.info("Unzipping file...")
    with zipfile.ZipFile(ZIP_PATH, "r") as zip_ref:
        zip_ref.extractall(DATA_DIR)
    logger.info("Unzip complete. CSVs saved to data folder.")


if __name__ == "__main__":
    try:
        download_zip()
        unzip_file()
        logger.info("Extraction job finished successfully.")
    except Exception as e:
        logger.error(f"Extraction job failed: {e}")