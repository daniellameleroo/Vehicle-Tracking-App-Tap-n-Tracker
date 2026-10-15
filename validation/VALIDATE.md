# validate.py

Checks that the loaded database is identical to the 11 Parquet files, which is what the Phase 1 rubric grades. It never modifies data.

## Run

With Docker (from the repo root, Parquet files in `data/`):

```bash
docker compose run --rm validate
```

Without Docker:

```bash
pip install -r requirements.txt
export DATABASE_URL="postgresql://USER:PASSWORD@HOST:5432/DBNAME"   # Render's External Database URL
python validation/validate.py --data data
```

Use `--tables trip location_ping` to check only some tables. Exit code is 0 on PASS and 1 on any FAIL.

## What it checks, per table

| Check | Rubric item it protects |
|---|---|
| Table exists in `public` | -15 per missing table |
| Column names match the schema exactly | -6 per column |
| Column types match, including `geometry(Point/LineString/Polygon, 4326)` and `timestamp` without time zone | -5 per column |
| Row count, missing keys, extra keys, duplicate keys | -3 to -10 per table |
| NULL count per column equals Parquet; no `NaN` in double columns | -10 per table (data mismatch) |
| Every cell equal to Parquet: text byte-for-byte, doubles exactly, timestamps to the microsecond, geometry as EWKB hex | -10 per table (data mismatch) |
| PostGIS installed, server encoding UTF8 | |
| Primary and foreign keys present (warning only) | |

## Tested

Ran against the Docker PostGIS database loaded with `ETL/scriptproyecto.sql` and `ETL/main.py`: all 11 tables PASS in about 2 seconds. Then injected faults and every one was caught: NaN instead of NULL headings, 5 deleted trips, an accent stripped from a name, `timestamptz` instead of `timestamp`, untyped geometry and SRID 0, a renamed column, rounded doubles, and a dropped table.

## Common ETL pitfalls it will flag

- Writing pandas `NaN` into `heading_deg` instead of NULL (300 rows).
- Converting geometry with `ST_GeomFromText` / `ST_SetSRID` instead of loading the hex EWKB as-is.
- Using `timestamptz` or timezone-aware datetimes.
- Running the ETL twice without truncating first.
