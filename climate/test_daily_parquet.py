"""A missing provider day stays missing and repeated seasons share one site-day."""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pyarrow.parquet as pq

import daily_parquet as daily


class DailyParquetTest(unittest.TestCase):
    @patch.object(daily, "ee")
    def test_provider_values_and_gaps(self, ee):
        collection = ee.ImageCollection.return_value.filterDate.return_value.select.return_value
        result = collection.toBands.return_value.reduceRegions.return_value.getInfo
        result.side_effect = [
            {"features": [{"properties": {"site": 0, "20010101_precipitation": 0}}]},
            {"features": [{"properties": {"site": 0, "20010101_temperature_2m_min": 273.15,
                                           "20010101_temperature_2m_max": 275.15}}]},
        ]
        first = date(2001, 1, 1)
        with tempfile.TemporaryDirectory() as folder:
            path = daily.sample_month(first, {(0., 1.): [(first, date(2001, 1, 2))]}, Path(folder))
            t = pq.read_table(path)
            self.assertEqual(t["rain_mm"].to_pylist(), [0., None])
            self.assertEqual(t["tmin_c"].to_pylist(), [0., None])
            self.assertEqual(t["tmax_c"].to_pylist(), [2., None])
            self.assertEqual(t["date"].to_pylist(), [first, date(2001, 1, 2)])
