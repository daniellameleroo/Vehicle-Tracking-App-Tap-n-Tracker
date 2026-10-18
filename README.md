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


# Car Tracking Project

## Phase I – Database and ETL

**Course:** CIIC 4060 / ICOM 5016 – Introduction to Database Systems  
**University:** University of Puerto Rico – Mayagüez Campus  
**Semester:** Fall 2026

## 1. Project Overview

The Car Tracking Project uses PostgreSQL 17 with PostGIS to store vehicle, driver, trip, parking, road, and GPS location information.

Phase I includes the database schema, a Python ETL pipeline for importing 11 Parquet datasets, and a validation script to verify the imported records.

The project supports two database environments:

- **Docker:** Local database for development and ETL testing.
- **Render:** Cloud-hosted production database containing the official datasets.

## 2. System Requirements

The following software is required:

| Software | Purpose |
|---|---|
| Python 3.13 | Runs the ETL and validation scripts |
| pip | Installs Python dependencies |
| Docker Desktop | Runs the local PostgreSQL testing environment |
| WSL 2 | Supports Docker Desktop on Windows |
| PostgreSQL 17 | Relational database engine |
| PostGIS | Provides geographic data types and functions |
| DataGrip (optional) | Visualizes and queries the database |
| Git | Downloads and manages the repository |

The project was tested on Windows using PowerShell, Python 3.13, and a Docker container based on `postgis/postgis:17-3.5`.

## 3. Python Dependencies

The project requires these Python packages:

| Package | Purpose |
|---|---|
| `pyarrow` | Reads the Parquet datasets |
| `psycopg2-binary` | Connects the ETL script to PostgreSQL |
| `psycopg[binary]` | Connects the validation script to PostgreSQL |
| `python-dotenv` | Loads database configuration from `.env` |

### Installing Dependencies

Open PowerShell in the root directory of the project.

Create a Python virtual environment:

```powershell
python -m venv .venv
```

Install the required packages:

```powershell
.\.venv\Scripts\python.exe -m pip install pyarrow psycopg2-binary "psycopg[binary]" python-dotenv
```

To verify the installation:

```powershell
.\.venv\Scripts\python.exe -c "import pyarrow, psycopg2, psycopg, dotenv; print('Libraries OK')"
```

Expected output:

```text
Libraries OK
```

## 4. Project Structure

```text
Car-Tracking/
├── schema.sql
├── .env
├── .gitignore
├── README.md
├── ETL/
│   ├── main.py
│   └── validate.py
└── data/
    ├── driver.parquet
    ├── fuel_type.parquet
    ├── location_ping.parquet
    ├── parking_area.parquet
    ├── road_segment.parquet
    ├── trip.parquet
    ├── vehicle.parquet
    ├── vehicle_assignment.parquet
    ├── vehicle_kind.parquet
    ├── vehicle_status.parquet
    └── vehicle_type.parquet
```

The `data` directory must contain the 11 official Parquet files. These datasets must retain their original values.

The `.env` file must remain private and must not be committed to GitHub.

## 5. Method 1 – Local Database Using Docker

Docker provides an isolated PostgreSQL database for testing the ETL without modifying the production database.

### Step 1: Start Docker

Open Docker Desktop and wait until the Docker Engine is running.

Verify the installation:

```powershell
docker --version
docker ps
```

### Step 2: Download PostgreSQL with PostGIS

```powershell
docker pull postgis/postgis:17-3.5
```

### Step 3: Create the Database Container

```powershell
docker run -d --name car-tracking-db -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=YOUR_LOCAL_PASSWORD -e POSTGRES_DB=car_tracking -p 127.0.0.1:5433:5432 -v car_tracking_data:/var/lib/postgresql/data postgis/postgis:17-3.5
```

Replace `YOUR_LOCAL_PASSWORD` with a password selected for the local testing environment.

If the container already exists, start it instead:

```powershell
docker start car-tracking-db
```

### Step 4: Verify PostgreSQL and PostGIS

```powershell
docker exec car-tracking-db pg_isready -U postgres -d car_tracking
```

Expected output includes:

```text
accepting connections
```

Verify PostGIS:

```powershell
docker exec car-tracking-db psql -U postgres -d car_tracking -c "SELECT PostGIS_Version();"
```

### Step 5: Create the Database Schema

Connect to the local database using DataGrip or another PostgreSQL-compatible SQL client.

Use these connection settings:

| Setting | Value |
|---|---|
| Host | `127.0.0.1` |
| Port | `5433` |
| Database | `car_tracking` |
| Username | `postgres` |
| Password | Your local Docker password |

Run `schema.sql` to create the 11 project tables. Execute the schema only when setting up a new database.

### Step 6: Configure `.env` for Docker

Create a `.env` file in the root project directory:

```dotenv
DATABASE_URL=postgresql://postgres:YOUR_LOCAL_PASSWORD@127.0.0.1:5433/car_tracking
DATA_DIR=./data
```

Replace the example password with the actual Docker password.

The ETL must load `.env` using `python-dotenv`, or the environment variables must be provided through PowerShell.

### Step 7: Run the ETL

When the tables are empty:

```powershell
.\.venv\Scripts\python.exe .\ETL\main.py --data .\data
```

The ETL reads the Parquet files and imports their contents into PostgreSQL.

If the database already contains the dataset, rerunning the command normally may produce a `duplicate key value violates unique constraint` error.

For a controlled re-import in the **local Docker testing database only**:

```powershell
.\.venv\Scripts\python.exe .\ETL\main.py --data .\data --replace-data
```

This command deletes the existing records from the project tables and reloads the datasets. Do not use it against the production database without authorization.

### Step 8: Validate the Data

```powershell
.\.venv\Scripts\python.exe .\ETL\validate.py --data .\data
```

The validation script compares the database structure, record counts, column values, constraints, and geometries against the original Parquet files.

Expected result:

```text
RESULT: PASS (0 warnings)
```

## 6. Method 2 – Production Database Using Render

The production database is hosted on Render.

### Database Information

| Setting | Value |
|---|---|
| Cloud provider | Render |
| Database engine | PostgreSQL 17 |
| Database name | `dbclass_6ipx` |
| Port | `5432` |
| Extension | PostGIS |
| Validation username | `car_tracking_validator` |
| SSL | Required |

The database already contains the official project datasets.

### Option A: Access Using DataGrip

1. Open DataGrip.
2. Select **New Data Source → PostgreSQL**.
3. Enter the external hostname from Render.
4. Set the port to `5432`.
5. Set the database to `dbclass_6ipx`.
6. Enter the authorized username and password.
7. Enable the required SSL configuration.
8. Select **Test Connection** and save the connection.

Example SQL query:

```sql
SELECT COUNT(*)
FROM public.location_ping;
```

Expected result:

```text
28041
```

### Option B: Access Using Python

To validate the production data, configure `.env` using the read-only account:

```dotenv
DATABASE_URL=postgresql://car_tracking_validator:VALIDATOR_PASSWORD@RENDER_HOST:5432/dbclass_6ipx?sslmode=require
DATA_DIR=./data
```

Replace the placeholders with the credentials supplied securely by the database administrator. Passwords containing URL-special characters must be encoded appropriately.

The validation program can then be executed:

```powershell
.\.venv\Scripts\python.exe .\ETL\validate.py --data .\data
```

Expected result:

```text
RESULT: PASS (0 warnings)
```

The production database has already been populated. There is no need to run `main.py` again against Render.

### Read-Only Validator Account

The `car_tracking_validator` account was created specifically for database verification.

It can read the 11 project tables, but does not have permissions to insert, update, delete, truncate, or create tables in the project schema.

The password is distributed separately to authorized users and is not stored in the repository.

## 7. Validation Results

The following results were obtained after running the ETL and validation scripts.

| Table | Imported records |
|---|---:|
| vehicle_kind | 5 |
| fuel_type | 2 |
| vehicle_status | 2 |
| driver | 12 |
| road_segment | 4,086 |
| parking_area | 224 |
| vehicle_type | 8 |
| vehicle | 30 |
| vehicle_assignment | 42 |
| location_ping | 28,041 |
| trip | 300 |
| **Total** | **32,752** |

**Final validation result: PASS (0 warnings).**

Both the local Docker database and the Render production database passed the automated validation checks during project testing.

## 8. Troubleshooting

**Error: `duplicate key value violates unique constraint`**

The database already contains records with the same primary keys. Use a fresh testing database or the controlled `--replace-data` option in Docker.

**Error: `DATABASE_URL is not set`**

The database connection environment variable was not configured or `.env` was not loaded successfully.

**Error: `invalid dsn`**

Check the PostgreSQL connection string. Avoid additional quotation marks, spaces, or unencoded special characters in the password.

**Error: `connection refused`**

Verify the database host, port, and Docker container status.

**Error: `permission denied for table`**

The connected account lacks the required privileges. The read-only validator account cannot execute the ETL's insertion operations.

**Error: `ModuleNotFoundError`**

Install the Python dependencies in the active virtual environment.

## 9. Security Notes

- Never commit `.env` or production passwords to GitHub.
- Store credentials securely and share them only with authorized users.
- Use the read-only account for validation.
- Use the local Docker database for repeated ETL testing.
- Avoid printing database connection strings in application output.
- Do not rerun the import against the populated production database.

The `.gitignore` should include:

```gitignore
.env
.venv/
__pycache__/
```

## 10. Project Status

- [x] PostgreSQL 17 and PostGIS configured.
- [x] Eleven database tables created.
- [x] Database schema exported to SQL.
- [x] Docker testing environment configured.
- [x] Python ETL executed successfully.
- [x] 32,752 official records imported into Render.
- [x] Database validation completed with zero warnings.
- [x] Read-only validation account created and tested.
