import hashlib
import json
import os
import sys
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from database import connect, reset_schema, schema_name


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.c = connect()
        self.schema = 'commerce_test_' + uuid.uuid4().hex
        reset_schema(self.c, self.schema)
        self.c.execute((ROOT / 'sql/00_schema.sql').read_text())
        self.c.execute("INSERT INTO Regions VALUES(1,'Test','Test')")
        for cid in range(1, 5):
            self.c.execute("INSERT INTO Customers VALUES(%s, 'Test', '', '', 1, '2020-01-01')", (cid,))
        self.c.execute("INSERT INTO Products VALUES(1,'Test','Test',0.10)")
        orders = [(1,1,'2025-01-02',False), (2,1,'2025-04-02',False),
                  (3,2,'2025-01-01',False), (4,2,'2025-04-02',True),
                  (5,3,'2025-01-03',False), (6,4,'2025-01-02',False),
                  (7,4,'2025-01-02',False)]
        for row in orders:
            self.c.execute('INSERT INTO Orders VALUES(%s,%s,%s,%s)', row)
        # Order 7 intentionally has no lines. Its value must remain NULL.
        for oid in range(1, 7):
            self.c.execute('INSERT INTO OrderDetails VALUES(%s,%s,1,3)', (oid, oid))
        self.c.execute((ROOT / 'sql/01_models.sql').read_text())
        self.addCleanup(self.c.close)
        self.addCleanup(self.c.rollback)  # Test schemas and records are never committed.

    def test_90_day_boundaries_and_same_day_repeat(self):
        rows = {r[0]: r[1:] for r in self.c.execute(
            'SELECT customer_id,eligible_90d,repeated_90d FROM customer_activity')}
        self.assertEqual(rows, {1:(1,1), 2:(1,0), 3:(0,0), 4:(1,1)})

    def test_missing_line_order_counted_with_unknown_amount(self):
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM order_facts').fetchone()[0], 7)
        self.assertEqual(self.c.execute(
            'SELECT line_count,gross_cents FROM order_facts WHERE order_id=7').fetchone(), (0,None))

    def test_exact_money_and_order_return_semantics(self):
        self.assertEqual(self.c.execute(
            'SELECT SUM(gross_cents),SUM(returned_cents),SUM(retained_cents) FROM order_facts'
        ).fetchone(), (180,30,150))

    def test_calendar_spine_keeps_empty_months(self):
        rows = self.c.execute((ROOT / 'sql/analysis/02_monthly.sql').read_text()).fetchall()
        self.assertEqual([str(r[0]) for r in rows],
                         ['2025-01-01','2025-02-01','2025-03-01','2025-04-01'])
        for row in rows[1:3]:
            self.assertEqual(row[1:5], (0,0,0,0))
            self.assertIsNone(row[5])
        self.assertEqual(rows[0][-1], 'Partial boundary month')
        self.assertEqual(rows[-1][-1], 'Partial boundary month')

    def test_quarter_cohorts_and_no_eligible_customers(self):
        self.c.execute("INSERT INTO Customers VALUES(5,'New','','',1,'2020-01-01')")
        self.c.execute("INSERT INTO Orders VALUES(8,5,'2025-04-01',FALSE)")
        rows = self.c.execute((ROOT / 'sql/analysis/06_repeat_90d.sql').read_text()).fetchall()
        self.assertEqual(rows[0][0], '2025-Q1')
        self.assertEqual(rows[1], ('2025-Q2',1,0,0,None))

    def test_postgresql_constraints_reject_orphans_and_invalid_amounts(self):
        for statement in [
            "INSERT INTO Orders VALUES(9,999,'2025-04-02',FALSE)",
            'INSERT INTO Products VALUES(2,\'Invalid\',\'Test\',-0.01)',
            'INSERT INTO OrderDetails VALUES(9,1,1,0)',
        ]:
            with self.subTest(statement=statement):
                with self.assertRaises(psycopg.IntegrityError):
                    with self.c.transaction():
                        self.c.execute(statement)

    def test_rebuild_is_repeatable_and_preserves_other_objects(self):
        self.c.execute('CREATE TABLE unrelated_notes (note text)')
        self.c.execute("INSERT INTO unrelated_notes VALUES ('keep')")
        reset_schema(self.c, self.schema)
        self.c.execute((ROOT / 'sql/00_schema.sql').read_text())
        self.assertEqual(self.c.execute('SELECT * FROM unrelated_notes').fetchone(), ('keep',))
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM Orders').fetchone()[0], 0)

    def test_external_dependencies_are_not_deleted(self):
        other = 'commerce_other_' + uuid.uuid4().hex
        self.c.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(other)))
        self.c.execute(sql.SQL('CREATE VIEW {}.keep AS SELECT * FROM {}.order_facts').format(
            sql.Identifier(other), sql.Identifier(self.schema)))
        with self.assertRaises(psycopg.errors.DependentObjectsStillExist):
            with self.c.transaction():
                reset_schema(self.c, self.schema)
        self.assertEqual(self.c.execute(sql.SQL('SELECT COUNT(*) FROM {}.keep').format(
            sql.Identifier(other))).fetchone()[0], 7)


class ConfigurationTests(unittest.TestCase):
    def test_public_and_nonproject_schemas_are_rejected(self):
        for name in ['public', 'sales', 'pg_catalog', 'commerce; DROP SCHEMA public', 'commerce_' + 'x'*64]:
            with self.subTest(name=name), patch.dict(os.environ, {'COMMERCE_SCHEMA': name}):
                with self.assertRaises(ValueError):
                    schema_name()


class PackageTests(unittest.TestCase):
    def test_all_exports_match_pre_migration_snapshot(self):
        baseline = json.loads((ROOT / 'tests/fixtures/pre_migration_export_checksums.json').read_text())
        actual = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in sorted((ROOT / 'data/exports').glob('*.csv'))}
        self.assertEqual(actual, baseline)

    def test_packaged_data_matches_sql_exports(self):
        with zipfile.ZipFile(ROOT / 'tableau/Commerce.twbx') as z:
            wb = ET.fromstring(z.read('Commerce.twb'))
            for cn in wb.findall('datasources/datasource/connection'):
                filename = cn.get('filename')
                self.assertEqual(z.read('Data/' + filename), (ROOT / 'data/exports' / filename).read_bytes())
            names = {w.get('name') for w in wb.findall('worksheets/worksheet')}
            self.assertEqual(len(names), 16)
            self.assertEqual(len(wb.findall('dashboards/dashboard')), 2)
            for zone in wb.findall('dashboards/dashboard/zones/zone'):
                if zone.get('name'):
                    self.assertIn(zone.get('name'), names)

    def test_no_absolute_or_external_connection(self):
        wb = ET.parse(ROOT / 'tableau/Commerce.twb')
        for cn in wb.findall('datasources/datasource/connection'):
            self.assertEqual(cn.get('class'), 'textscan')
            self.assertEqual(cn.get('directory'), 'Data')


if __name__ == '__main__':
    unittest.main()
