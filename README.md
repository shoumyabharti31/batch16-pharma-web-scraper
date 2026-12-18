# Pharmaceutical Web Scraper

## Overview

A Python-based web scraping application that extracts pharmaceutical product information from multiple HTML catalog pages, processes and standardizes the extracted data, and loads the results into a PostgreSQL staging table.

The application supports both local HTML file processing and HTTP-based retrieval. It uses BeautifulSoup for HTML parsing, Pandas for data processing, and SQLAlchemy for database operations.

## Features

- Configuration-driven execution using `configparser`.
- Multi-page HTML extraction using BeautifulSoup.
- Support for local file reading and HTTP requests.
- Data cleaning and price normalization.
- Handling of missing manufacturer information.
- Duplicate removal based on SKU.
- CSV export for data backup.
- Transaction-based database loading.
- Logging to console and file.

## Project Structure

```text
batch16-pharma-web-scraper/
├── config/
├── data/incoming/html_catalog/
├── logs/
├── output/
├── sql/
├── src/
├── .gitignore
├── README.md
└── requirements.txt
```

## Technologies

Python | BeautifulSoup | Requests | Pandas | SQLAlchemy | PostgreSQL | Git

## Setup and Execution

**1. Install dependencies**

```bash
python -m pip install -r requirements.txt
```

**2. Configure the application**

Update database and scraping parameters in `config/settings.ini`.

**3. Run the scraper**

Execute from the project root:

```bash
python src/scrape_pharma_catalog.py
```

## Input and Output

**Input:** Two HTML catalog files containing pharmaceutical product details.

**Output:**
- `output/scraped_drug_catalog.csv`: Cleaned and normalized product data.
- `logs/web_scraper.log`: Application execution logs.
- `stg_scraped_drug_catalog`: Database staging table.

## Processing Summary

| Metric | Expected Records |
|---|---:|
| HTML pages processed | 2 |
| Product records extracted | 5 |
| Cold-chain products | 4 |
| Ambient products | 1 |

## Database

The application initializes the `stg_scraped_drug_catalog` table using the SQL schema provided in `sql/create_scraped_catalog_table.sql`.

PostgreSQL is the primary database. SQLite is supported as a fallback for local testing.