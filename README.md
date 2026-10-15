# car-tracking
Car Tracking Database Project - Phase I

## Docker (ETL + validation)

Put the 11 `.parquet` files in a `data/` folder, open Docker Desktop, then run:

```bash
docker compose up -d db            # local PostgreSQL 17 + PostGIS with the schema
docker compose run --rm etl        # load the Parquet files
docker compose run --rm validate   # check the DB matches the files; should end with RESULT: PASS
```

To use the Render database instead, add `DATABASE_URL=<Render External Database URL>` to a `.env` file.
