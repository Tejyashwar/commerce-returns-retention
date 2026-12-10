"""PostgreSQL connection and isolated, transactional project-schema setup."""
import os
import re
from pathlib import Path

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]


def schema_name():
    name = os.environ.get('COMMERCE_SCHEMA', 'commerce')
    # Never permit a build to reset public or an unrelated schema.
    if not re.fullmatch(r'commerce(?:_[a-z0-9_]+)?', name) or len(name) > 63:
        raise ValueError('COMMERCE_SCHEMA must be commerce or commerce_<lowercase_suffix> (max 63 characters)')
    return name


def connect():
    """Use DATABASE_URL or standard libpq PGDATABASE/PGHOST/PGUSER settings."""
    return psycopg.connect(os.environ.get('DATABASE_URL', ''))


def reset_schema(con, name):
    if not re.fullmatch(r'commerce(?:_[a-z0-9_]+)?', name) or len(name) > 63:
        raise ValueError('Refusing to reset a non-project schema')
    # RESTRICT intentionally refuses to delete dependencies in other schemas.
    exists = con.execute(
        'SELECT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname=%s)', (name,)
    ).fetchone()[0]
    if exists:
        _clear_schema(con, name)
    con.execute(sql.SQL('CREATE SCHEMA IF NOT EXISTS {}').format(sql.Identifier(name)))
    con.execute(sql.SQL('SET search_path TO {}, pg_catalog').format(sql.Identifier(name)))


def _clear_schema(con, name):
    # Drop only known project views and tables in dependency order. No CASCADE.
    for kind, names in (
        ('VIEW', ('customer_activity', 'order_facts', 'line_items')),
        ('TABLE', ('orderdetails', 'orders', 'products', 'customers', 'regions')),
    ):
        for item in names:
            con.execute(sql.SQL('DROP {} IF EXISTS {}.{} RESTRICT').format(
                sql.SQL(kind), sql.Identifier(name), sql.Identifier(item)))


def load_source(con):
    """Keep the attributed raw seed unchanged; load its INSERTs into typed tables."""
    con.execute((ROOT / 'sql/00_schema.sql').read_text())
    seed = (ROOT / 'data/raw/source_seed.sql').read_text()
    con.execute(seed[seed.index('INSERT INTO'):])
