"""Legacy RDS-to-SQLite workflow. Use make daily for the current Parquet products."""
import argparse
from datetime import date, timedelta
from hashlib import sha256
from importlib.metadata import version
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile

import pandas as pd

RAIN = "chirps_v3_daily_rnl"
TEMP = "agera_5"
DAY = timedelta(days=1)


def intervals(windows):
    """Fetch overlapping or adjacent site windows once, leaving gaps between trials."""
    merged = []
    for planting, harvest in sorted(set(windows)):
        start = date.fromisoformat(planting) - 30 * DAY
        end = date.fromisoformat(harvest)
        if end < start + 30 * DAY:
            raise ValueError("Harvest precedes planting")
        if merged and start <= merged[-1][1] + DAY:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def daily_values(fetch, point, start, end):
    calendar = pd.date_range(start, end)
    columns = []
    for provider, fields in [(RAIN, ["precipitation"]), (TEMP, ["min_temperature", "max_temperature"])]:
        frame = fetch(location_coord=point, date_from=start, date_to=end, source=provider,
                      variables=fields, verbose=False)
        frame = frame.set_index(pd.to_datetime(frame["date"]))[fields]
        if (not frame.index.is_unique or frame.index.hasnans
                or not frame.index.isin(calendar).all()):
            raise ValueError(f"Invalid or duplicate provider dates for {provider} at {point}")
        frame = frame.apply(pd.to_numeric, errors="raise").reindex(calendar)
        if frame.isin([float("inf"), -float("inf")]).any().any():
            raise ValueError(f"Nonfinite provider value for {point}")
        columns.append(frame)
    values = pd.concat(columns, axis=1)
    return [(stamp.date().isoformat(), *(None if pd.isna(v) else float(v) for v in row))
            for stamp, row in zip(calendar, values.itertuples(index=False, name=None))]


def build(db, rows, fetch, product_hash, toolkit_version):
    db.executescript("""
      CREATE TABLE sites(site_id INTEGER PRIMARY KEY, latitude REAL NOT NULL, longitude REAL NOT NULL,
                         UNIQUE(latitude,longitude));
      CREATE TABLE observations(source TEXT, source_row INTEGER, site_id INTEGER NOT NULL REFERENCES sites,
                         planting_date TEXT NOT NULL, harvest_date TEXT NOT NULL, PRIMARY KEY(source,source_row));
      CREATE TABLE daily(site_id INTEGER REFERENCES sites, date TEXT, rain_mm REAL,
                         tmin_c REAL, tmax_c REAL, PRIMARY KEY(site_id,date)) WITHOUT ROWID;
      CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT NOT NULL);
    """)
    db.executemany("INSERT INTO metadata VALUES (?,?)", [
        ("rds_sha256", product_hash), ("toolkit_version", toolkit_version),
        ("rain_provider", RAIN), ("temperature_provider", TEMP)])
    for point, group in rows.groupby(["latitude", "longitude"], sort=True):
        site = db.execute("INSERT INTO sites(latitude,longitude) VALUES (?,?)", point).lastrowid
        records = [(r.source, int(r.source_row), site, r.planting_date, r.harvest_date)
                   for r in group.itertuples()]
        db.executemany("INSERT INTO observations VALUES (?,?,?,?,?)", records)
        for start, end in intervals(zip(group.planting_date, group.harvest_date)):
            values = daily_values(fetch, point, start, end)
            db.executemany("INSERT INTO daily VALUES (?,?,?,?,?)",
                           ((site, *row) for row in values))
    db.commit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--project", required=True, help="Registered Earth Engine project")
    args = parser.parse_args()
    import ee
    import climate_toolkit as ct

    dataset = args.dataset.resolve(strict=True)
    output = dataset.with_name("era-carob-daily.sqlite")
    os.environ["GCP_PROJECT_ID"] = args.project
    ee.Initialize(project=args.project)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        windows = Path(temp) / "windows.csv"
        with dataset.open("rb") as stream:
            digest = sha256()
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
        subprocess.run(["Rscript", "climate/daily_windows.R", dataset, windows], check=True)
        rows = pd.read_csv(windows)
        staged = Path(temp) / output.name
        db = sqlite3.connect(staged)
        try:
            build(db, rows, ct.fetch_climate_data, digest.hexdigest(), version("climate-toolkit"))
            counts = db.execute("SELECT COUNT(*), COUNT(rain_mm), COUNT(tmin_c), COUNT(tmax_c) FROM daily").fetchone()
        finally:
            db.close()
        os.replace(staged, output)
        print(f"{output}: site-days, populated rain, Tmin, Tmax = {counts}")


if __name__ == "__main__":
    main()
