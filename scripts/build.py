#!/usr/bin/env python3
"""Rebuild PostgreSQL analytics, validated SQL exports, report and Tableau package."""
import csv
import hashlib
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

from database import connect, load_source, reset_schema, schema_name


def presentation_value(value):
    """Preserve the established CSV/JSON format after exact Decimal validation.

    Only final display values are converted. SQL money and reconciliation use
    exact NUMERIC/integer cents throughout; counts remain integers.
    """
    if isinstance(value, Decimal):
        return int(value) if value.as_tuple().exponent >= 0 else float(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def build():
    schema = schema_name()
    results = {}
    with connect() as con:
        reset_schema(con, schema)
        load_source(con)
        con.execute((ROOT / 'sql/01_models.sql').read_text())
        for path in sorted((ROOT / 'sql/analysis').glob('*.sql')):
            cursor = con.execute(path.read_text())
            headers = [d.name for d in cursor.description]
            results[path.stem[3:]] = [dict(zip(headers, row)) for row in cursor]
        from validate import validate
        checks = validate(con, results)
        # Commit only after every reconciliation passes. Failed builds roll back.

    displayed = {name: [{key: presentation_value(value) for key, value in row.items()}
                        for row in rows] for name, rows in results.items()}
    (ROOT / 'data/exports').mkdir(parents=True, exist_ok=True)
    for name, rows in displayed.items():
        with (ROOT / 'data/exports' / f'{name}.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    (ROOT / 'docs/validation.json').write_text(json.dumps(checks, indent=2) + '\n')
    from build_tableau import build_tableau
    build_tableau(ROOT)
    from report import make_report
    make_report(ROOT, displayed, checks)
    manifest = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted((ROOT / 'data/exports').glob('*.csv'))}
    (ROOT / 'docs/export_checksums.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'overview': displayed['overview'][0], 'checks': checks}, indent=2))


if __name__ == '__main__':
    build()
