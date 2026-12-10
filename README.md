# Commerce: Returns & Customer Retention

**Project by Tejyashwar**

**Tools:** SQL, PostgreSQL, Python, Tableau

A complete SQL-to-Tableau case study investigating returned sales value, repeat purchasing and customer recency. Built as a fresh analysis from the supplied dataset, with a reproducible pipeline and explicit data-quality handling.

![SQL-result overview](docs/overview.svg)

**[Download the Tableau workbook](tableau/Commerce.twbx)** · **[Read the findings](docs/REPORT.md)** · **[View validation results](docs/validation.json)**

## Business questions

1. How much recorded listed-price value remains after excluding returned orders?
2. Which categories create the largest returned-value exposure, and which regions have high order return rates?
3. What fraction of customers purchase again within 90 days, with equal follow-up time?
4. Which previously valuable customers merit a win-back pilot?
5. Which source defects could change management's interpretation?

## Results

| Metric | Result |
|---|---:|
| Orders / order lines | 1,000 / 2,000 |
| Purchasing customers | 199 |
| Recorded gross listed-price value | 2,757,346.10 CU |
| Recorded retained value | 2,049,059.34 CU |
| Recorded returned value | 708,286.76 CU |
| Order return rate (all 1,000 orders) | 24.9% |
| Repeat within 90 days | 44.4% (87 / 196 eligible customers) |
| Win-back review list | 32 customers |

**Coverage matters:** 147 orders have no lines, so their amounts remain unknown. Monetary results cover 853 orders with recorded lines. Also, 363 orders predate registration. Counts retain all orders; cohorts use first observed purchase. Values use supplied list prices in unspecified currency units (CU), not actual invoice revenue or profit. Coverage is 15 April 2023–14 April 2025; both boundary months are partial.

## Run the whole project

Requirements: PostgreSQL 15+, Python 3.10+, and Tableau Desktop to view the workbook. Install the Python PostgreSQL driver from `requirements.txt`. A running PostgreSQL server is required to rebuild; the committed CSVs and Tableau package open independently.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export PGDATABASE=commerce_returns_retention
createdb "$PGDATABASE"                 # one-time setup on your PostgreSQL server
python scripts/build.py
python -m unittest discover -s tests -v
```

The build connects using standard PostgreSQL settings (`PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` and a local password file), or `DATABASE_URL`. Do not commit connection credentials. On Windows, activate `.venv\Scripts\Activate.ps1` and set `$env:PGDATABASE="commerce_returns_retention"` in PowerShell. See the [PostgreSQL setup guide](docs/POSTGRESQL.md) for pgAdmin, Postgres.app, authentication and schema behavior.

The build executes the SQL, exports CSVs, validates the results, creates a portable Tableau package and generates an HTML report. Open `tableau/Commerce.twbx` in Tableau Desktop. The unpackaged `Commerce.twb` and its `Data/` folder are also included for editing. Open `docs/report.html` for the standalone report.

**SQL analysis:** All analytical transformations and business metrics are implemented in PostgreSQL SQL. Python orchestrates query execution, checks, exports and artifact generation. The database uses native dates, boolean return flags and exact numeric prices; analytical money is reconciled in integer minor units.

**Database setup:** The build recreates only the project's known views and tables in the `commerce` schema, in one transaction. It does not drop the database or use `CASCADE`; external dependencies cause a safe rollback. Use a dedicated portfolio database. The attributed raw seed is preserved unchanged; its INSERT statements load into the PostgreSQL schema in `sql/00_schema.sql`.

To inspect the database directly:

```sh
psql -d "$PGDATABASE"
```

```sql
SET search_path TO commerce, pg_catalog;
SELECT * FROM order_facts LIMIT 5;
SELECT * FROM customer_activity WHERE recency_days > 90;
```

All ten CSV exports match the pre-migration snapshot byte for byte. Automated tests also cover date boundaries, missing amounts, exact money, PostgreSQL constraints and schema isolation. GitHub Actions rebuilds and tests with PostgreSQL 15 and 18.

## Tableau dashboards

**01 Sales and Returns:** four headline KPIs, monthly retained value, returned value by category, order return rate by region, and value return rate by category.

**02 Customer Retention:** purchasing customers, eligible repeat rate, eligible-customer count, win-back review count, customer recency distribution, historical retained value by recency, first-order quarter repeat rate, and monthly order volume.

Sixteen editable worksheets use SQL-generated summary sources. Hover/select marks to inspect them. Sources have different grains: there is no shared global filter, and dashboard totals are full-period totals. Category order counts are not additive because an order can contain multiple categories. Recent cohorts without a complete observation window have a blank 90-day rate, not zero.

See [Tableau usage and refresh](docs/TABLEAU.md), [metric definitions](docs/METRICS.md), and [QA evidence](docs/QA.md).

## Project structure

```text
data/raw/              Attributed source schema + records and provenance hashes
sql/00_schema.sql      PostgreSQL source tables with native types and constraints
data/exports/          Ten SQL-generated datasets, including the customer review list
sql/01_models.sql      PostgreSQL line, order and customer-grain views
sql/analysis/          Ten independent business queries
scripts/               Rebuild, validation, report and Tableau authoring
tableau/               Packaged/editable workbooks and embedded CSVs
docs/                  Findings, dashboard preview, methodology and validation evidence
tests/                 Date-boundary, missing-value, money and package tests
```

## Source and authorship

Dataset schema and records were supplied in [Simran Subhash Ghag's e-commerce capstone](https://github.com/Simranghag22/ecommerce-analysis-sql-capstone), commit `04f0299ce7fdff88f4108a83034510f626f9b261`. Only table definitions and INSERT records were extracted; the original SQL analyses, Tableau dashboard, report and presentation are not included here. The new analysis, pipeline, report and dashboard were developed for Tejyashwar with Codex assistance. Dataset provenance is retained in `data/raw/provenance.json`.

No dataset license was supplied in the source snapshot. This repository does not grant additional rights over third-party material.
