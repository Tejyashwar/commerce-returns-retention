# PostgreSQL setup and migration

The project now executes its analytical SQL on PostgreSQL. Python uses Psycopg 3 to load the attributed source records, run all ten analysis queries, validate the results and regenerate portable CSV, Tableau and HTML deliverables.

## Requirements

- PostgreSQL 15 or newer, with a running server and the `psql` and `createdb` clients.
- Python 3.10 or newer and `pip install -r requirements.txt` in a virtual environment.
- A PostgreSQL role that can connect to the chosen database and create a schema there.

For Postgres.app on macOS, start the app and its server. If the clients are not on your PATH:

```sh
export PATH="/Applications/Postgres.app/Contents/Versions/latest/bin:$PATH"
```

Create a dedicated database once, then configure the build. Standard libpq variables work; the default user is your operating-system username unless you set `PGUSER`.

```sh
export PGDATABASE=commerce_returns_retention
# Set PGHOST, PGPORT and PGUSER if your installation requires them.
createdb "$PGDATABASE"
python scripts/build.py
python -m unittest discover -s tests -v
```

Configure passwords through PostgreSQL's normal local password file (`~/.pgpass`, or `pgpass.conf` on Windows) or your environment. A `DATABASE_URL` connection string is also supported and takes precedence over conflicting libpq variables. Do not store credentials in the repository. The project does not automatically read `.env` files.

In pgAdmin, register your server using its existing connection settings, create the `commerce_returns_retention` database, and use matching connection settings when running the Python build. Once built, open the Query Tool for that database:

```sql
SET search_path TO commerce, pg_catalog;
SELECT * FROM order_facts LIMIT 5;
SELECT * FROM customer_activity ORDER BY recency_days DESC;
```

The files in `sql/analysis/` can also be executed directly in that Query Tool after setting the search path. The Python build is the documented route for loading the source and creating the views.

## Schema behavior

The default schema is `commerce`. `COMMERCE_SCHEMA=commerce_demo` can select another project schema; names must be `commerce` or start with `commerce_` and use only lowercase letters, digits and underscores. `public` and PostgreSQL system schemas are rejected.

Each build drops and recreates only these known project objects in dependency order: `customer_activity`, `order_facts`, `line_items`, `orderdetails`, `orders`, `products`, `customers`, and `regions`. Existing content in those specific objects is replaced by the committed source snapshot. Unrelated tables are retained. The build uses `RESTRICT`, never `CASCADE`, so dependencies outside these objects stop the rebuild. The reset, load, analysis and 16 reconciliation checks run in one transaction; a failure rolls back database changes before exports are written.

Tests create unique project schemas in rollback-only transactions. They use the same connection configuration but do not reset the built `commerce` schema.

## Changes from the original engine

- PostgreSQL replaces the former SQLite runtime and local `.sqlite` database artifact.
- `sql/00_schema.sql` defines PostgreSQL-native dates, booleans, exact `NUMERIC` prices and integrity constraints.
- The unchanged raw seed remains the attributed source snapshot. Only its INSERT statements are loaded into the new typed tables. The original source hash in `data/raw/provenance.json` remains valid.
- Date subtraction replaces `julianday`; `generate_series` and `date_trunc` construct the monthly calendar spine; `to_char` defines acquisition quarters.
- `NULLS LAST` explicitly preserves customer-priority ordering across engines.
- Money remains exact during SQL calculations and independent Decimal validation. Conversion to the established CSV display format happens only after validation.
- All ten CSV exports match the pre-migration hashes in `tests/fixtures/pre_migration_export_checksums.json`. Tableau still uses the packaged SQL-generated CSVs rather than a live database connection.

## Validation

The migration was executed on PostgreSQL 18.6 in an isolated temporary cluster. All 16 reconciliation checks and all 12 automated tests passed, and two full builds produced identical CSV checksums. GitHub Actions exercises PostgreSQL 15 and 18 on each push and pull request.

The results remain 1,000 orders, 199 purchasing customers, a 24.9% order return rate, 87 of 196 eligible customers repeating within 90 days, and 32 customers for win-back review. Source limitations and analytical definitions are unchanged; see [metric definitions](METRICS.md) and [QA evidence](QA.md).
