import json,tempfile,unittest
from pathlib import Path
from seo_audit.report import public_demo,write_report
from seo_audit.demo import build_demo

class ReportTests(unittest.TestCase):
    def test_public_snapshot_is_canonical_and_deterministic(self):
        with tempfile.TemporaryDirectory() as t:
            a=Path(t)/'a';b=Path(t)/'b';public_demo(a);public_demo(b)
            self.assertEqual(json.loads((a/'audit.json').read_text()),build_demo())
            for path in a.iterdir():self.assertEqual(path.read_bytes(),(b/path.name).read_bytes())
    def test_csv_formula_protection(self):
        report=build_demo();report['pages'][0]['title']='=1+1'
        with tempfile.TemporaryDirectory() as t:
            write_report(report,Path(t));self.assertIn("'=1+1",(Path(t)/'pages.csv').read_text())
    def test_public_report_contains_only_fixture_urls(self):
        report=build_demo();self.assertTrue(all(x['url'].startswith('https://store.example.test/') for x in report['pages']))
