from pathlib import Path
import argparse
import os
import pyarrow.parquet as pq
import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv

load_dotenv()


# Order for table loading to respect foreign keys
TABLES_IN_ORDER = [
    "vehicle_kind",
    "fuel_type",
    "vehicle_status",
    "driver",
    "road_segment",
    "parking_area",
    "vehicle_type",
    "vehicle",
    "vehicle_assignment",
    "location_ping",
    "trip",
]

# Columns with EWKB geometry strings
GEOMETRY_COLUMNS = {
    "location_ping": {"geom"},
    "road_segment": {"geom"},
    "parking_area": {"geom"},
    "trip": {"start_geom", "end_geom"},
}

BATCH_SIZE = 1000



# Connect to database using url
def get_connection():
    database_url = os.environ.get("DATABASE_URL")
    print(database_url)

    if not database_url:
        raise ValueError("DATABASE_URL is not set. Please configure .env file.")            
            
    return psycopg2.connect(database_url)


# Reads parquet files. Returns column names as 'columns' and records as 'rows'
def read_parquet(path):
    table = pq.read_table(path)
    columns = table.column_names
    rows = table.to_pylist()

    return columns, rows


# Inserts table data into connected database
def insert_rows(cursor, table_name, columns, rows):
    column_sql = sql.SQL(", ").join(sql.Identifier(column) for column in columns)

    # %s is used as a parameter placeholder for ordinary colums
    # Geometry columns use PostGIS functions to decode EWKB hexadecimal
    value_sql = sql.SQL(", ").join(
        sql.SQL("ST_GeomFromEWKB(decode(%s, 'hex'))")
        if column in GEOMETRY_COLUMNS.get(table_name, set())
        else sql.Placeholder()
        for column in columns
    )

    insert_sql = sql.SQL("insert into {} ({}) values ({})").format(
        sql.Identifier(table_name), column_sql, value_sql,
    )

    # Insert in small batches to avoid one big database operation
    for start in range(0, len(rows), BATCH_SIZE):
        batch = rows[start : start + BATCH_SIZE]
        parameters = []

        for row in batch:
            values = []

            for column in columns:
                value = row[column]

                values.append(value)

            parameters.append(tuple(values))

        cursor.executemany(insert_sql, parameters)



def main():
    parser = argparse.ArgumentParser()

    # Clear listed tables before loading data
    # CASCADE may also truncate tables that reference these tables
    parser.add_argument("--replace-data", action="store_true")

    parser.add_argument("--data", default=os.environ.get("DATA_DIR"), help="folder with the Parquet files")
    
    args = parser.parse_args()

    folder_path = args.data or input("Enter path for folder with Parquet files: ")
    data_folder = Path(folder_path)

    with get_connection() as conn:
        with conn.cursor() as cursor:
            if args.replace_data:
                table_names = sql.SQL(", ").join(sql.Identifier(name) for name in TABLES_IN_ORDER)
                cursor.execute(sql.SQL("truncate table {} cascade").format(table_names))

            for table_name in TABLES_IN_ORDER:
                file_path = data_folder / f"{table_name}.parquet"
                columns, rows = read_parquet(file_path)
                insert_rows(cursor, table_name, columns, rows)
                print(f"{table_name}: {len(rows)} rows")



if __name__ == "__main__":
    main()
