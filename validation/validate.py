import argparse
import math
import os
import sys
from datetime import datetime

import psycopg
import pyarrow.parquet as pq

GEOM = "geometry"
EXPECTED = {
    "vehicle_kind": {"vehicle_kind_id": "bigint", "name": "text"},
    "fuel_type": {"fuel_type_id": "bigint", "name": "text"},
    "vehicle_status": {"vehicle_status_id": "bigint", "name": "text"},
    "vehicle_type": {
        "vehicle_type_id": "bigint", "vehicle_kind_id": "bigint", "fuel_type_id": "bigint",
        "emissions_rating": "double precision", "created_at": "timestamp without time zone",
    },
    "driver": {
        "driver_id": "bigint", "first_name": "text", "last_name": "text",
        "license_number": "text", "hired_at": "timestamp without time zone",
    },
    "vehicle": {
        "vehicle_id": "bigint", "vehicle_type_id": "bigint", "vehicle_status_id": "bigint",
        "plate_number": "text", "make": "text", "model": "text", "year": "bigint",
        "created_at": "timestamp without time zone",
    },
    "vehicle_assignment": {
        "assignment_id": "bigint", "vehicle_id": "bigint", "driver_id": "bigint",
        "assigned_from": "timestamp without time zone", "assigned_to": "timestamp without time zone",
    },
    "location_ping": {
        "ping_id": "bigint", "vehicle_id": "bigint", "ts": "timestamp without time zone",
        "geom": (GEOM, "POINT", 4326), "speed_kph": "double precision", "heading_deg": "double precision",
    },
    "road_segment": {
        "road_id": "bigint", "name": "text", "speed_limit_kph": "bigint",
        "geom": (GEOM, "LINESTRING", 4326), "created_at": "timestamp without time zone",
        "is_oneway": "boolean", "direction": "text",
    },
    "parking_area": {
        "parking_area_id": "bigint", "name": "text", "capacity": "bigint",
        "geom": (GEOM, "POLYGON", 4326), "created_at": "timestamp without time zone",
    },
    "trip": {
        "trip_id": "bigint", "vehicle_id": "bigint", "start_ts": "timestamp without time zone",
        "end_ts": "timestamp without time zone", "start_geom": (GEOM, "POINT", 4326),
        "end_geom": (GEOM, "POINT", 4326), "distance_km": "double precision",
    },
}
FOREIGN_KEYS = {
    ("vehicle_type", "vehicle_kind_id"), ("vehicle_type", "fuel_type_id"),
    ("vehicle", "vehicle_type_id"), ("vehicle", "vehicle_status_id"),
    ("vehicle_assignment", "vehicle_id"), ("vehicle_assignment", "driver_id"),
    ("location_ping", "vehicle_id"), ("trip", "vehicle_id"),
}
MAX_EXAMPLES = 5


class Report:
    def __init__(self):
        self.failures = 0
        self.warnings = 0

    def ok(self, msg):
        print(f"  PASS  {msg}")

    def fail(self, msg):
        self.failures += 1
        print(f"  FAIL  {msg}")

    def warn(self, msg):
        self.warnings += 1
        print(f"  WARN  {msg}")


def is_geom(spec):
    return isinstance(spec, tuple)


def db_columns(cur, table):
    cur.execute(
        """
        SELECT a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull
        FROM pg_attribute a
        JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname = %s AND a.attnum > 0 AND NOT a.attisdropped
        ORDER BY a.attnum
        """,
        (table,),
    )
    return {name: fmt for name, fmt, _ in cur.fetchall()}


def check_structure(cur, table, rep):
    cols = db_columns(cur, table)
    if not cols:
        rep.fail(f"table '{table}' not found in schema public")
        return False
    expected = EXPECTED[table]
    missing = [c for c in expected if c not in cols]
    extra = [c for c in cols if c not in expected]
    if missing:
        rep.fail(f"missing or misnamed columns: {missing}")
    if extra:
        rep.fail(f"unexpected columns: {extra}")
    if not missing and not extra:
        rep.ok(f"columns match ({len(expected)})")

    bad_types = []
    for col, spec in expected.items():
        if col not in cols:
            continue
        actual = cols[col].lower()
        if is_geom(spec):
            want = f"geometry({spec[1]},{spec[2]})".lower()
            if actual.replace(" ", "") != want:
                bad_types.append(f"{col}: {cols[col]} (want {want})")
        elif actual != spec:
            bad_types.append(f"{col}: {cols[col]} (want {spec})")
    if bad_types:
        for b in bad_types:
            rep.fail(f"type mismatch {b}")
    else:
        rep.ok("column types match")
    return True


def check_constraints(cur, table, rep):
    cur.execute(
        """
        SELECT con.contype, array_agg(att.attname)
        FROM pg_constraint con
        JOIN pg_class c ON c.oid = con.conrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_attribute att ON att.attrelid = c.oid AND att.attnum = ANY (con.conkey)
        WHERE n.nspname = 'public' AND c.relname = %s AND con.contype IN ('p', 'f')
        GROUP BY con.oid, con.contype
        """,
        (table,),
    )
    rows = cur.fetchall()
    pk_col = next(iter(EXPECTED[table]))
    if not any(t == "p" and cols == [pk_col] for t, cols in rows):
        rep.warn(f"no primary key on {pk_col}")
    fk_cols = {cols[0] for t, cols in rows if t == "f" and len(cols) == 1}
    for t, c in FOREIGN_KEYS:
        if t == table and c not in fk_cols:
            rep.warn(f"no foreign key on {c}")


def parquet_rows(path, columns):
    table = pq.read_table(path)
    data = {c: table[c].to_pylist() for c in columns if c in table.column_names}
    pk = columns[0]
    rows = {}
    for i, key in enumerate(data[pk]):
        rows[key] = {c: data[c][i] for c in data}
    return rows, table


def db_rows(cur, table, columns):
    exprs = []
    for col in columns:
        spec = EXPECTED[table][col]
        if is_geom(spec):
            exprs.append(f"upper(encode(ST_AsEWKB({col}, 'NDR'), 'hex')) AS {col}")
        else:
            exprs.append(col)
    cur.execute(f"SELECT {', '.join(exprs)} FROM public.{table} ORDER BY {columns[0]}")
    rows = {}
    dupes = 0
    for rec in cur:
        key = rec[0]
        if key in rows:
            dupes += 1
        rows[key] = dict(zip(columns, rec))
    return rows, dupes


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) and isinstance(b, float):
        if math.isnan(a) or math.isnan(b):
            return math.isnan(a) and math.isnan(b)
        return a == b
    if isinstance(a, datetime) and isinstance(b, datetime):
        return a.tzinfo is None and b.tzinfo is None and a == b
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    return a == b


def show(v):
    if v is None:
        return "NULL"
    s = repr(v)
    return s if len(s) <= 60 else s[:57] + "..."


def check_data(cur, table, path, rep):
    columns = [c for c in EXPECTED[table]]
    src, arrow = parquet_rows(path, columns)
    present = set(db_columns(cur, table))
    columns = [c for c in columns if c in present and c in arrow.column_names]
    db, dupes = db_rows(cur, table, columns)

    if len(db) + dupes == len(src):
        rep.ok(f"row count {len(src)}")
    else:
        rep.fail(f"row count: database {len(db) + dupes}, parquet {len(src)} (diff {len(db) + dupes - len(src):+d})")
    if dupes:
        rep.fail(f"{dupes} duplicate primary keys in database")
    missing = [k for k in src if k not in db]
    extra = [k for k in db if k not in src]
    if missing:
        rep.fail(f"{len(missing)} rows missing from database, e.g. {columns[0]}={missing[:MAX_EXAMPLES]}")
    if extra:
        rep.fail(f"{len(extra)} rows in database not in parquet, e.g. {columns[0]}={extra[:MAX_EXAMPLES]}")

    for col in columns:
        src_nulls = arrow[col].null_count
        db_nulls = sum(1 for r in db.values() if r[col] is None)
        if src_nulls != db_nulls:
            rep.fail(f"{col}: {db_nulls} NULLs in database, {src_nulls} in parquet")
        if EXPECTED[table][col] == "double precision":
            db_nan = sum(1 for r in db.values() if isinstance(r[col], float) and math.isnan(r[col]))
            if db_nan:
                rep.fail(f"{col}: {db_nan} NaN values in database (parquet nulls must load as NULL)")

    clean = True
    for col in columns[1:]:
        diffs = [(k, src[k][col], db[k][col]) for k in src if k in db and not same(src[k][col], db[k][col])]
        if diffs:
            clean = False
            examples = "; ".join(f"{columns[0]}={k}: parquet {show(a)} vs db {show(b)}"
                                 for k, a, b in diffs[:MAX_EXAMPLES])
            rep.fail(f"{col}: {len(diffs)} values differ. {examples}")
    if clean:
        rep.ok("all values identical to parquet")


def main():
    ap = argparse.ArgumentParser(description="Validate the Phase 1 database against the Parquet files.")
    ap.add_argument("--data", required=True, help="directory containing the 11 .parquet files")
    ap.add_argument("--dsn", default=os.environ.get("DATABASE_URL"), help="Postgres URL (default: $DATABASE_URL)")
    ap.add_argument("--tables", nargs="*", default=list(EXPECTED), help="only check these tables")
    args = ap.parse_args()
    if not args.dsn:
        ap.error("pass --dsn or set DATABASE_URL")

    rep = Report()
    with psycopg.connect(args.dsn) as conn, conn.cursor() as cur:
        cur.execute("SELECT version(), current_setting('server_encoding'), current_setting('client_encoding')")
        version, server_enc, client_enc = cur.fetchone()
        print(version.split(",")[0])
        cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'postgis'")
        postgis = cur.fetchone()
        print("== database")
        if postgis:
            rep.ok(f"postgis {postgis[0]} installed")
        else:
            rep.fail("postgis extension not installed")
        if server_enc.upper() != "UTF8":
            rep.fail(f"server_encoding is {server_enc}; accented names need UTF8")

        for table in args.tables:
            print(f"== {table}")
            path = os.path.join(args.data, f"{table}.parquet")
            if not os.path.exists(path):
                rep.fail(f"parquet file not found: {path}")
                continue
            if not check_structure(cur, table, rep):
                continue
            check_constraints(cur, table, rep)
            check_data(cur, table, path, rep)

    print()
    if rep.failures:
        print(f"RESULT: FAIL ({rep.failures} failures, {rep.warnings} warnings)")
        sys.exit(1)
    print(f"RESULT: PASS ({rep.warnings} warnings)")


if __name__ == "__main__":
    main()
