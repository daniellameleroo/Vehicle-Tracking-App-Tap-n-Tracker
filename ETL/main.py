from pathlib import Path
import argparse
import os
import pyarrow.parquet as pq
import psycopg2
from psycopg2 import sql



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

GEOMETRY_COLUMNS = {
    "location_ping": {"geom"},
    "road_segment": {"geom"},
    "parking_area": {"geom"},
    "trip": {"start_geom", "end_geom"},
}

BATCH_SIZE = 1000



def get_connection():
    database_url = os.environ.get("DATABASE_URL")
    try:
        if database_url:
            return psycopg2.connect(database_url)
        conn = psycopg2.connect(
            host="localhost",
            database="your_database_name",
            user="postgres",
            password="your_password",
            port="5432"  # 5432 is the default PostgreSQL port
        )
        return conn
    except Exception as error:
        print(f"Error connecting to database: {error}")
        raise


def read_parquet(path):
    table = pq.read_table(path)
    columns = table.column_names
    rows = table.to_pylist()

    return columns, rows


def insert_rows(cursor, table_name, columns, rows):
    column_sql = sql.SQL(", ").join(sql.Identifier(column) for column in columns)

    value_sql = sql.SQL(", ").join(
        sql.SQL("ST_GeomFromEWKB(decode(%s, 'hex'))")
        if column in GEOMETRY_COLUMNS.get(table_name, set())
        else sql.Placeholder()
        for column in columns
    )

    insert_sql = sql.SQL("insert into {} ({}) values ({})").format(
        sql.Identifier(table_name), column_sql, value_sql,
    )

    for start in range(0, len(rows), BATCH_SIZE):
        batch = rows[start : start + BATCH_SIZE]
        parameters = []

        for row in batch:
            values = []

            for column in columns:
                value = row[column]

                if column in GEOMETRY_COLUMNS.get(table_name, set()):
                    value = prepare_geometry(value)

                values.append(value)

            parameters.append(tuple(values))

        cursor.executemany(insert_sql, parameters)


def prepare_geometry(value):
    if value is None:
        return None

    return value



def main():
    parser = argparse.ArgumentParser()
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



# # Establish connection
# try:
#     with psycopg2.connect(
#         host="localhost",
#         database="your_database_name",
#         user="postgres",
#         password="your_password",
#         port="5432"  # 5432 is the default PostgreSQL port
#     ) as conn:
        
#         # Create a cursor to execute SQL commands
#         with conn.cursor() as cursor:
#             # Execute a simple test query
#             cursor.execute("SELECT version();")
            
#             # Fetch and print the result
#             db_version = cursor.fetchone()
#             print(f"Connected successfully! PostgreSQL version: {db_version}")

# except Exception as error:
#     print(f"Error connecting to database: {error}")
