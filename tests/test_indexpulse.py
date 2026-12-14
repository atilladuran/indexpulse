import datetime as dt
import unittest
from indexpulse import analyze

class AnalyticsTests(unittest.TestCase):
    def test_daily_totals(self):
        rows = [{'index':'logs-2026.01.01','docs.count':'86400','pri.store.size':'100','store.size':'200'}]
        days, skipped = analyze(rows,None,None,dt.date(2026,1,2))
        self.assertEqual(skipped,0)
        self.assertEqual(days[0]['estimated_eps'],1)
        self.assertEqual(days[0]['store_bytes'],200)

    def test_invalid_and_current(self):
        rows = [{'index':'invalid'}, {'index':'logs-2026.01.02','docs.count':'1','pri.store.size':'1','store.size':'1'}]
        days, skipped = analyze(rows,None,None,dt.date(2026,1,2))
        self.assertEqual(days,[])
        self.assertEqual(skipped,1)
