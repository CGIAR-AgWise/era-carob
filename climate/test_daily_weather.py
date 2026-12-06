import sqlite3
import unittest

import pandas as pd

from daily_weather import build


class DailyCompanionTest(unittest.TestCase):
    def test_overlapping_trials_share_days_and_preserve_missing_values(self):
        rows = pd.DataFrame([
            ("era", 1, 7., 8., "2003-05-11", "2003-05-15"),
            ("carob", 1, 7., 8., "2003-05-12", "2003-05-16"),
            ("era", 2, 7., 8., "2004-05-11", "2004-05-15"),
        ], columns=["source", "source_row", "latitude", "longitude", "planting_date", "harvest_date"])
        calls = []

        def fetch(**params):
            calls.append(params)
            days = pd.date_range(params["date_from"], params["date_to"])
            fields = params["variables"]
            if fields == ["precipitation"]:
                days = days[1:]  # first day absent, second day genuine zero
            result = pd.DataFrame({"date": days})
            for field in fields:
                result[field] = 0 if field == "precipitation" else 22
            return result

        with sqlite3.connect(":memory:") as db:
            build(db, rows, fetch, "fixture", "test")
            self.assertEqual(len(calls), 4)
            self.assertEqual(db.execute("SELECT count(*) FROM sites").fetchone(), (1,))
            self.assertEqual(db.execute("SELECT count(*) FROM daily").fetchone(), (71,))
            self.assertEqual(db.execute("SELECT rain_mm,tmin_c FROM daily ORDER BY date LIMIT 2").fetchall(),
                             [(None, 22.), (0., 22.)])
            self.assertEqual(db.execute("""SELECT count(*) FROM observations o JOIN daily d USING(site_id)
                WHERE source='carob' AND source_row=1 AND date BETWEEN date(planting_date,'-30 days') AND harvest_date""").fetchone(), (35,))
            self.assertEqual(db.execute("SELECT count(*) FROM daily WHERE date='2003-12-01'").fetchone(), (0,))


if __name__ == "__main__":
    unittest.main()
