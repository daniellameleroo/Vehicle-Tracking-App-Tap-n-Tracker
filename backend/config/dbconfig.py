import os

POOL_CONFIG ={
    "minconn": 5,
    "maxconn": 10,
}
PG_DB_CONFIG = {
    "dsn": os.environ.get("DATABASE_URL"),
}