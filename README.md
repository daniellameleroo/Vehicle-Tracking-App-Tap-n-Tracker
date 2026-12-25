cat > README.md <<'EOF'
# Tap-n-Tracker: Vehicle Tracking Web App

A full-stack fleet-tracking application that loads, stores, and visualizes **28,000+ GPS pings** for vehicles, drivers, trips, and parking areas. Built by a team of 3 for CIIC 4060 / ICOM 5016 (Introduction to Database Systems) at the University of Puerto Rico, Mayagüez, Fall 2026, and deployed on Render.

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%2017-4169E1?logo=postgresql&logoColor=white)
![PostGIS](https://img.shields.io/badge/PostGIS-3.5-2E7D32)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

## Features

- **Live vehicle map:** latest GPS ping for each vehicle on an interactive map
- **Breadcrumb trails:** a vehicle's route for a selected day
- **Daily ping chart:** GPS activity over time
- **Parking areas:** parking zones and the vehicles inside them, using PostGIS spatial queries
- **Drivers, vehicle assignments, and trips:** browse and manage fleet records
- **Accounts:** sign up and log in

## Architecture

```
Streamlit web app  -->  FastAPI REST API (39 endpoints)  -->  PostgreSQL 17 + PostGIS
 (interactive maps)      handler / DAO layers,                  (Docker locally,
                         parameterized SQL                       Render in production)
                                  ^
                 Python ETL: loads 11 Parquet datasets
                 + validation script that checks the data
```

| Folder | What's inside |
|---|---|
| `ETL/` | Python pipeline that loads the 11 Parquet datasets into PostgreSQL |
| `validation/` | Script that checks the database matches the source files |
| `backend/` | FastAPI app: routes, handlers, DAOs, utilities, and SQL migrations |
| `web_application/` | Streamlit front end with interactive maps and charts |
| `docs/` | Setup guide and database changelog |

## My contributions

- Built FastAPI endpoints for drivers, vehicle assignments, and signup/login, using a handler/DAO pattern and parameterized SQL (to prevent SQL injection)
- Built Streamlit pages with interactive maps, connected to the API
- Wrote a database migration that adds identity keys and unique constraints to protect data integrity
- Set up the Dockerized PostGIS database and validated the data load against the source Parquet files
- Wrote a **181-check test script covering all 39 endpoints**, audited the API against the project spec, and fixed bugs until it was fully compliant
- Helped manage the project across the team

## Run it locally

Requirements: Docker Desktop, plus the 11 project `.parquet` files in a `data/` folder.

```bash
docker compose up -d db            # PostgreSQL 17 + PostGIS with the schema
docker compose run --rm etl        # load the Parquet files
docker compose run --rm validate   # should end with RESULT: PASS
```

To point at a hosted database instead, put `DATABASE_URL=<your database URL>` in a `.env` file. Never commit that file. Full setup steps are in [docs/SETUP.md](docs/SETUP.md).

## Team

Built with [Teammate Name](https://github.com/teammate1) and [Teammate Name](https://github.com/teammate2).
EOF
head -1 README.md
