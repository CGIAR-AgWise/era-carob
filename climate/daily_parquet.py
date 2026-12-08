"""Extract CHIRPS rainfall and ERA5-Land temperatures for linked observation windows."""
import argparse
import calendar
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from functools import partial
import hashlib
import json
import time
import os
from pathlib import Path
import tempfile

import ee
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from daily_weather import intervals

RAIN = "UCSB-CHC/CHIRPS/V3/DAILY_RNL"
TEMP = "ECMWF/ERA5_LAND/DAILY_AGGR"
FIELDS = ["latitude", "longitude", "date", "rain_mm", "tmin_c", "tmax_c"]
SCHEMA = pa.schema([(name, pa.date32() if name == "date" else pa.float64()) for name in FIELDS])


def month_windows(dataset):
    cols = ["latitude", "longitude", "planting_date", "harvest_date"]
    parquet = pq.ParquetFile(dataset)
    meta = json.loads(parquet.schema_arrow.metadata[b"era_carob"])
    features = [rule["variable"] for rule in meta["climate_metadata"]["rules"]]
    rows = parquet.read(columns=cols + features).to_pandas()
    rows = rows.loc[rows[features].notna().any(axis=1), cols].drop_duplicates()
    months = {}
    for point, group in rows.groupby(["latitude", "longitude"]):
        for start, end in intervals(zip(group.planting_date, group.harvest_date)):
            while start <= end:
                month = start.replace(day=1)
                last = min(end, start.replace(day=calendar.monthrange(start.year, start.month)[1]))
                months.setdefault(month, {}).setdefault(point, []).append((start, last))
                start = last + timedelta(days=1)
    return months


def sample_month(month, windows, folder):
    target = folder / f"{month:%Y%m}.parquet"
    if target.is_file():
        return target
    points = list(windows)
    fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([lon, lat]), {"site": i})
                               for i, (lat, lon) in enumerate(points)])
    end = month + timedelta(days=calendar.monthrange(month.year, month.month)[1])
    weather = {}
    for asset, bands in [(RAIN, ["precipitation"]),
                         (TEMP, ["temperature_2m_min", "temperature_2m_max"])]:
        collection = ee.ImageCollection(asset).filterDate(month.isoformat(), end.isoformat()).select(bands)
        image = collection.toBands()
        # Keep the native affine grid. Rounded metre scales can move boundary sites to adjacent cells.
        result = image.reduceRegions(collection=fc, reducer=ee.Reducer.first(), crs=collection.first().select(0).projection()).getInfo()
        returned_sites = [feature["properties"]["site"] for feature in result["features"]]
        if sorted(returned_sites) != list(range(len(points))):
            raise ValueError(f"Incomplete site response for {asset} in {month}")
        for feature in result["features"]:
            props = feature["properties"]
            site = props["site"]
            for key, value in props.items():
                if key == "site" or value is None:
                    continue
                stamp, band = key.split("_", 1)
                day = date.fromisoformat(f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}")
                weather.setdefault((site, day), {})[band] = value

    rows = []
    for i, (lat, lon) in enumerate(points):
        for first, last in windows[(lat, lon)]:
            for offset in range((last - first).days + 1):
                day = first + timedelta(days=offset)
                values = weather.get((i, day), {})
                lo, hi = (values.get("temperature_2m_" + k) for k in ("min", "max"))
                rows.append((lat, lon, day, values.get("precipitation"),
                             None if lo is None else lo - 273.15, None if hi is None else hi - 273.15))
    frame = pd.DataFrame(rows, columns=FIELDS)
    tab = pa.Table.from_pandas(frame, schema=SCHEMA, preserve_index=False)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        staged = Path(temp) / target.name
        pq.write_table(tab, staged, compression="zstd")
        os.replace(staged, target)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--project", required=True)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    dataset = args.dataset
    product_hash = hashlib.sha256(dataset.read_bytes()).hexdigest()
    months = month_windows(dataset)
    ee.Initialize(project=args.project)
    folder = dataset.parent / ".daily-cache" / "native-grid-v1" / product_hash
    folder.mkdir(parents=True, exist_ok=True)
    ordered_months = sorted(months)
    output = dataset.with_name("era-carob-daily.parquet")
    schema = SCHEMA.with_metadata({b"dataset_sha256": product_hash.encode(), b"provider_rain": RAIN.encode(),
                                   b"provider_temperature": TEMP.encode(), b"sampling": b"native provider grid at trial coordinates", b"units": b"rain_mm:mm/day; tmin_c,tmax_c:degC"})
    with tempfile.TemporaryDirectory(dir=dataset.parent) as temp:
        final = Path(temp) / output.name
        with ThreadPoolExecutor(args.workers) as pool, pq.ParquetWriter(final, schema, compression="zstd") as writer:
            for idx, part in enumerate(pool.map(partial(process, months=months, folder=folder), ordered_months), 1):
                writer.write_table(pq.read_table(part, schema=schema))
                if idx % 25 == 0:
                    print(f"Completed {idx}/{len(ordered_months)} months", flush=True)
        os.replace(final, output)


def process(month, months, folder):
    for attempt in range(4):
        try:
            return sample_month(month, months[month], folder)
        except ee.EEException:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


if __name__ == "__main__":
    main()
