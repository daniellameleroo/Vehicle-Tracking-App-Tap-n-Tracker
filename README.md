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

## 11. Phase II – REST API Development

### Project Overview

Phase II extends the Car Tracking Database Project by implementing a RESTful API using Python, FastAPI, PostgreSQL 17, and PostGIS.

The API provides endpoints for managing vehicle information, drivers, road segments, parking areas, GPS location records, vehicle assignments, and other project entities.

The application follows the **Handler/DAO architecture** required for the project.

### Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming language |
| FastAPI | REST API framework |
| Pydantic | Request validation and data models |
| PostgreSQL 17 | Relational database |
| PostGIS | Geographic data management |
| psycopg2 | PostgreSQL database connectivity |
| SimpleConnectionPool | Database connection pooling |
| Uvicorn | ASGI application server |
| Docker | Local PostgreSQL testing environment |
| Render | Cloud database and API deployment |
| Swagger UI | Interactive API documentation |

### Backend Architecture

The REST API follows a layered architecture:

**Main → Handler → DAO → PostgreSQL**

- **main.py:** Defines the REST API endpoints and receives HTTP requests.
- **Handler:** Implements business rules, validates requests, and manages HTTP errors.
- **DAO:** Executes SQL queries and database operations.
- **Pydantic Models:** Define and validate request and response data structures.
- **GeometryUtils:** Provides reusable GeoJSON geometry validation and conversion.

This architecture separates the API routing, business logic, and database access layers.

### Backend Directory Structure

```text
backend/
├── main.py
├── config/
│   └── dbconfig.py
├── dao/
│   ├── road_dao.py
│   ├── ping_dao.py
│   ├── parking_dao.py
│   └── ...
├── handler/
│   ├── road_handler.py
│   ├── ping_handler.py
│   ├── parking_handler.py
│   └── ...
└── utils/
    └── geometry.py
```

Additional DAO and Handler modules implement the remaining project entities.

### API Endpoints

All API endpoints use the `/api/v1` prefix.

| Resource | Supported Operations |
|---|---|
| Vehicles | GET, POST, PUT, DELETE |
| Drivers | GET, POST, PUT, DELETE |
| Road Segments | GET, POST, PUT, DELETE |
| Parking Areas | GET, POST, PUT, DELETE |
| Location Pings | GET, POST, PUT, DELETE |
| Vehicle Assignments | GET, POST, PUT, DELETE |

Additional endpoints include:

- `GET /api/v1/road-segments/geojson`
- `GET /api/v1/vehicles/{vehicle_id}/pings`
- `GET /api/v1/vehicles/{vehicle_id}/current_location`

Endpoint parameters, JSON request formats, and response structures are documented in Swagger UI.

### GeoJSON and PostGIS

The API supports geographic data using GeoJSON and PostGIS.

Supported geometry types include:

- **Point:** GPS location records.
- **LineString:** Road segments.
- **Polygon:** Parking areas.

The GeometryUtils class provides common geometry validation and conversion methods.

Geographic data is handled using SRID 4326 (WGS84).

PostGIS functions include:

- `ST_GeomFromGeoJSON`
- `ST_AsGeoJSON`
- `ST_SetSRID`
- `ST_Intersects`
- `ST_MakeEnvelope`
- `ST_IsValid`

### Running the API Locally

Open PowerShell in the repository's root directory.

Create a Python virtual environment if one does not already exist:

```powershell
python -m venv .venv
```

Install project dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure the `DATABASE_URL` environment variable using a local PostgreSQL connection.

Start Docker Desktop and verify that the local database is running.

Navigate to the backend directory:

```powershell
cd backend
```

Start the FastAPI server:

```powershell
& "..\.venv\Scripts\python.exe" -m uvicorn main:app --reload
```

The local application will be available at:

```text
http://127.0.0.1:8000
```

Swagger UI:

```text
http://127.0.0.1:8000/docs
```

### API Deployment on Render

The FastAPI application is deployed as a Render Web Service.

**Public API URL:**

[https://car-tracking-api-poic.onrender.com](https://car-tracking-api-poic.onrender.com)

**Swagger UI:**

[https://car-tracking-api-poic.onrender.com/docs](https://car-tracking-api-poic.onrender.com/docs#/)

Render Web Service configuration:

| Setting | Configuration |
|---|---|
| Runtime | Python |
| Root Directory | Repository root |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn main:app --app-dir backend --host 0.0.0.0 --port $PORT` |
| Database | PostgreSQL 17 with PostGIS |

The application connects to the database using the `DATABASE_URL` environment variable.

The Render Internal Database URL is configured securely within the Web Service environment settings.

Database credentials are not included in the repository.

### API Testing

Swagger UI provides an interactive interface for testing API endpoints.

For each endpoint, users can inspect:

- Request parameters
- JSON request bodies
- HTTP response codes
- Response formats
- Validation errors

Expected HTTP status codes include:

| HTTP Code | Description |
|---|---|
| 200 | Successful request |
| 201 | Resource created |
| 400 | Invalid request |
| 404 | Resource not found |
| 422 | Validation error, where applicable |
| 500 | Internal server error |

CRUD operations should be tested against the local Docker database to prevent modifications to production data.

The deployed API can be checked using read-only GET requests.

### Security and Environment Configuration

- Database credentials are managed using environment variables.
- The `.env` file must not be committed to GitHub.
- Production credentials should not be exposed in application logs.
- PostgreSQL permissions should be restricted according to each account's responsibilities.
- Test records should not remain in the production database.

### Phase II Deployment Status

- [x] REST API developed using FastAPI.
- [x] Handler/DAO architecture implemented.
- [x] Pydantic request models integrated.
- [x] PostGIS geometry operations incorporated.
- [x] API Web Service deployed to Render.
- [x] Swagger UI accessible through the public URL.
- [x] Complete endpoint validation and regression testing.
- [x] Verify all API responses against the Phase II specification.
- [x] Confirm final production database configuration.


## 12. Phase III – Web Application Development

### Project Overview

Phase III extends the Car Tracking Project with a web application built using Streamlit. The application provides an interactive interface for accessing vehicle location information, road segments, parking areas, and user authentication through the REST API developed in Phase II.

### Live Deployment

| Service | URL |
|---|---|
| Streamlit Web Application | [Open application](https://car-tracking-streamlit.onrender.com/) |
| FastAPI Documentation | [Swagger UI](https://car-tracking-api-poic.onrender.com/docs) |
| GitHub Classroom Repository | [Group 8](https://github.com/DB-UPRM/intro-to-db-dbprojectfall2026-group-8) |

### System Architecture

```text
Streamlit Web Application
          |
          | HTTP requests / JSON
          v
FastAPI REST API (/api/v1)
          |
          | Handler / DAO
          v
PostgreSQL 17 + PostGIS
```

Streamlit communicates with FastAPI through HTTP requests. FastAPI handles database access using the existing PostgreSQL database hosted on Render. The frontend does not require direct database credentials.

### Frontend Directory Structure

```text
web_application/
├── app.py
├── api_client.py
├── auth_page.py
├── requirements.txt
└── views/
    ├── breadcrumb.py
    ├── daily_pings.py
    ├── latest_pings.py
    ├── parking.py
    └── roads.py
```

### Technologies and Dependencies

| Package | Version | Purpose |
|---|---|---|
| Streamlit | 1.67.0 | Web application interface |
| requests | 2.34.2 | HTTP communication with FastAPI |
| folium | 1.0.0 | Interactive maps |
| streamlit-folium | 0.28.1 | Folium map integration in Streamlit |
| plotly | 7.2.0 | Interactive data visualization |

The frontend dependencies are listed in `web_application/requirements.txt`.

### Web Application Features

The frontend includes views for latest vehicle location pings, daily pings, vehicle breadcrumbs, road segments, and parking areas. It also includes a user registration and login interface. The `api_client.py` module provides reusable HTTP request functions and reads the API base URL from the environment.

### User Authentication and Database Migration

Phase III introduces the `users` table through `backend/migrations/002_users.sql`. The frontend communicates with the following authentication endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/auth/signup` | Register a user |
| POST | `/api/v1/auth/login` | Authenticate a user |

The migration has been applied to the Render database (`dbclass_6ipx`). For a new database or an existing database that has not received the migration, connect using an authorized database account and check:

```sql
SELECT current_database(), current_user;
SELECT to_regclass('public.users');
```

If the second query returns `NULL`, review and execute `backend/migrations/002_users.sql` against the intended database. Run the second query again to verify that it returns `users`. If the table already exists, do not rerun the migration merely to deploy the frontend.

### Running Streamlit Locally

From the repository root, open PowerShell. Create a virtual environment if one does not already exist:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r web_application\requirements.txt
```

To use the deployed REST API:

```powershell
$env:API_BASE_URL = "https://car-tracking-api-poic.onrender.com/api/v1"
.\.venv\Scripts\python.exe -m streamlit run web_application\app.py
```

To use the local REST API instead, start FastAPI as described in Phase II and set:

```powershell
$env:API_BASE_URL = "http://localhost:8000/api/v1"
```

The local Streamlit application is normally available at `http://localhost:8501`.

### Streamlit Deployment on Render

The frontend is hosted as a separate Render Web Service, using the same GitHub Classroom repository as the backend.

| Setting | Configuration |
|---|---|
| Runtime | Python 3 |
| Branch | `main` |
| Root Directory | `web_application` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `streamlit run app.py --server.address 0.0.0.0 --server.port $PORT` |
| Environment Variable | `API_BASE_URL` |
| API_BASE_URL Value | `https://car-tracking-api-poic.onrender.com/api/v1` |

The API base URL must include `/api/v1` and must not include `/docs` or a trailing slash. If using a free Render instance, the service may suspend after inactivity and require time to restart.

### Application Testing

Use the deployed Streamlit application to verify the following:

- User registration and login with an authorized test account.
- Rejection of invalid login credentials.
- Latest and daily vehicle location pings.
- Vehicle breadcrumb, road segment, and parking area views.
- Communication between Streamlit, FastAPI, and PostgreSQL.

To verify that a test account was stored, an authorized database user can run:

```sql
SELECT user_id, username FROM public.users;
```

Do not expose passwords, password hashes, or database credentials in documentation or screenshots. Avoid modifying official production records during testing.

### Phase III Deployment Status

- [x] Streamlit frontend deployed on Render.
- [x] FastAPI linked to the GitHub Classroom repository.
- [x] User table migration applied to the Render database.
- [x] Authentication endpoints visible in Swagger UI.
- [ ] Confirm successful end-to-end registration and login from Streamlit.
- [ ] Confirm final regression testing of all deployed frontend views.
