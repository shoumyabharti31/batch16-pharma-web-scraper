#########################################################################
#
# Script name: scrape_pharma_catalog.py
#
# Objective:
# To automate multi-page pharmaceutical catalog scraping, HTML data
# extraction, data cleaning, normalization, CSV export, and database
# loading using Python, BeautifulSoup, and Pandas.
#
# Created By: Shoumya Bharti
#
# Created Date: 18/12/2026
#
# Modified Date:
#
# Comment:
# This script reads pharmaceutical catalog information from multiple
# HTML pages, extracts drug details using BeautifulSoup, standardizes
# product identifiers and prices, handles missing manufacturer data,
# removes duplicate records, exports the cleaned catalog to CSV, and
# loads the processed records into a relational database.
#
#########################################################################


#########################################################################
#
# PSEUDOCODE:
#
# Step 1: Import the required Python libraries.
# Step 2: Read configuration settings and define project paths.
# Step 3: Configure logging for the console and log file.
# Step 4: Create the database connection and initialize the table.
# Step 5: Read HTML pages from local files or HTTP requests.
# Step 6: Parse HTML and extract pharmaceutical product details.
# Step 7: Clean prices, normalize values, and handle missing data.
# Step 8: Create a DataFrame and remove duplicate product records.
# Step 9: Export the CSV and load records into the database.
# Step 10: Log the processing summary and close the connection.
#
#########################################################################


# STEP 1: Import the required Python libraries.

import configparser
import logging
import re
import sys
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


# STEP 2: Read configuration settings and define project paths.

BASE_DIR = Path(__file__).resolve().parent.parent

config = configparser.ConfigParser()
config.read(BASE_DIR / "config" / "settings.ini")

db_config = config["database"]
scrape_config = config["scraping"]
path_config = config["paths"]

local_html_dir = BASE_DIR / scrape_config["local_html_dir"]

page_files = [
    filename.strip()
    for filename in scrape_config["page_files"].split(",")
    if filename.strip()
]

output_csv = BASE_DIR / path_config["output_csv"]
log_file = BASE_DIR / path_config["log_file"]
sql_file = BASE_DIR / path_config["sql_init_file"]


# STEP 3: Configure logging for the console and log file.

log_file.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding="utf-8")
    ]
)

logger = logging.getLogger(__name__)


# STEP 4: Create the database connection and initialize the table.

database_url = (
    f"postgresql+psycopg2://{db_config['user']}:"
    f"{db_config['password']}@{db_config['host']}:"
    f"{db_config['port']}/{db_config['dbname']}"
)

engine = create_engine(database_url)

try:
    with engine.begin() as conn:
        conn.execute(
            text(sql_file.read_text(encoding="utf-8"))
        )

    logger.info("PostgreSQL connection established.")
    logger.info("Database table verified successfully.")

except SQLAlchemyError as error:

    logger.warning("PostgreSQL connection failed: %s", error)
    logger.info("Switching to SQLite for local testing.")

    engine.dispose()

    sqlite_path = BASE_DIR / "pharma_catalog.db"
    engine = create_engine(f"sqlite:///{sqlite_path}")

    with engine.begin() as conn:
        conn.execute(
            text(sql_file.read_text(encoding="utf-8"))
        )

    logger.info("SQLite database and table initialized.")


# STEP 5: Read HTML pages from local files or HTTP requests.

def fetch_html(filename):

    if scrape_config.getboolean("use_local_files"):

        file_path = local_html_dir / filename

        try:
            html_content = file_path.read_text(encoding="utf-8")

            logger.info("Read local HTML file: %s", filename)

            return html_content

        except OSError as error:

            logger.error(
                "Unable to read %s: %s",
                filename,
                error
            )

            return None

    url = (
        f"{scrape_config['base_url'].rstrip('/')}/{filename}"
    )

    try:
        response = requests.get(
            url,
            timeout=scrape_config.getint("request_timeout_sec")
        )

        response.raise_for_status()

        logger.info("Successfully fetched HTML page: %s", filename)

        return response.text

    except requests.RequestException as error:

        logger.error(
            "HTTP request failed for %s: %s",
            filename,
            error
        )

        return None


# STEP 6: Parse HTML and extract pharmaceutical product details.

def extract_text(card, selector, default=""):

    tag = card.select_one(selector)

    if tag:
        return tag.get_text(strip=True)

    return default


def parse_products(html_content, filename):

    soup = BeautifulSoup(html_content, "html.parser")

    drug_cards = soup.select("div.drug-card")

    records = []

    for card in drug_cards:

        sku_code = card.get("data-sku", "").strip().upper()

        if not sku_code:
            logger.warning(
                "Product without SKU skipped on %s",
                filename
            )
            continue

        drug_name = extract_text(
            card, "h2.drug-name"
        )

        therapeutic_area = extract_text(
            card, "span.therapeutic-area"
        )

        dosage_form = extract_text(
            card, "span.dosage-form"
        )

        raw_price = extract_text(
            card, "span.unit-price"
        )

        storage_tag = extract_text(
            card, "span.storage-tag"
        )

        stock_status = extract_text(
            card, "span.stock-status"
        )

        manufacturer = extract_text(
            card, "span.manufacturer", "UNKNOWN"
        )

        records.append({
            "sku_code": sku_code,
            "drug_name": drug_name,
            "therapeutic_area": therapeutic_area,
            "dosage_form": dosage_form,
            "raw_price": raw_price,
            "storage_tag": storage_tag,
            "stock_status": stock_status,
            "manufacturer": manufacturer,
            "source_page": filename
        })

    logger.info(
        "Extracted %d product records from %s",
        len(records),
        filename
    )

    return records


# STEP 7: Clean prices, normalize values, and handle missing data.

def normalize_products(records):

    normalized_records = []

    for record in records:

        clean_price = re.sub(
            r"[^0-9.]",
            "",
            record["raw_price"]
        )

        unit_price = (
            float(clean_price)
            if clean_price
            else 0.0
        )

        requires_cold_chain = (
            "cold-chain" in record["storage_tag"].lower()
        )

        normalized_records.append({
            "sku_code": record["sku_code"],
            "drug_name": record["drug_name"],
            "therapeutic_area": record["therapeutic_area"],
            "dosage_form": record["dosage_form"],
            "unit_price_usd": unit_price,
            "requires_cold_chain": requires_cold_chain,
            "stock_status": record["stock_status"].upper(),
            "manufacturer": record["manufacturer"],
            "source_page": record["source_page"]
        })

    logger.info(
        "Normalized %d pharmaceutical records.",
        len(normalized_records)
    )

    return normalized_records


# STEP 8: Create a DataFrame and remove duplicate product records.

all_records = []

for filename in page_files:

    html_content = fetch_html(filename)

    if html_content is not None:

        products = parse_products(
            html_content,
            filename
        )

        all_records.extend(products)


normalized_records = normalize_products(all_records)

df = pd.DataFrame(normalized_records)

if not df.empty:

    df = df.drop_duplicates(
        subset=["sku_code"],
        keep="first"
    )

    logger.info(
        "Total unique product records: %d",
        len(df)
    )

else:

    logger.warning("No pharmaceutical records were extracted.")


# STEP 9: Export the CSV and load records into the database.

if not df.empty:

    output_csv.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        output_csv,
        index=False
    )

    logger.info(
        "CSV backup exported successfully: %s",
        output_csv
    )

    try:

        with engine.begin() as conn:

            if engine.dialect.name == "sqlite":

                conn.execute(
                    text(
                        "DELETE FROM stg_scraped_drug_catalog"
                    )
                )

            else:

                conn.execute(
                    text(
                        "TRUNCATE TABLE stg_scraped_drug_catalog"
                    )
                )

            df.to_sql(
                "stg_scraped_drug_catalog",
                con=conn,
                if_exists="append",
                index=False
            )

        logger.info(
            "Database loading completed successfully."
        )

    except SQLAlchemyError as error:

        logger.exception(
            "Database loading failed: %s",
            error
        )

        raise


# STEP 10: Log the processing summary and close the connection.

if not df.empty:

    cold_chain_count = int(
        df["requires_cold_chain"].sum()
    )

    ambient_count = (
        len(df) - cold_chain_count
    )

    logger.info("========== PROCESSING SUMMARY ==========")

    logger.info(
        "HTML files configured: %d",
        len(page_files)
    )

    logger.info(
        "Total product records loaded: %d",
        len(df)
    )

    logger.info(
        "Cold-chain products: %d",
        cold_chain_count
    )

    logger.info(
        "Ambient products: %d",
        ambient_count
    )

    logger.info("========================================")

else:

    logger.warning(
        "Processing finished without product records."
    )

engine.dispose()

logger.info("Database connection closed.")
logger.info("Web scraping process completed.")