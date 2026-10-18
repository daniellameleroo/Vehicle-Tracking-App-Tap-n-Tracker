## Render Production Database – Instructor Access

The Car Tracking production database is hosted on Render using PostgreSQL 17 with the PostGIS extension.

The database contains all 11 required tables and 32,752 records imported from the official Parquet datasets.

A dedicated read-only account has been created to allow the instructor to inspect and validate the database without modifying its contents.

### Database Connection Information

| Setting | Value |
|---|---|
| Cloud Provider | Render |
| Database Engine | PostgreSQL 17 |
| Database Name | `dbclass_6ipx` |
| Host | `[INSERT EXTERNAL HOSTNAME FROM RENDER]` |
| Port | `5432` |
| Username | `car_tracking_validator` |
| Password | Provided securely to the instructor |
| SSL Mode | `require` |
| PostGIS | Enabled |

### Option 1: Connect Using DataGrip

1. Open DataGrip.
2. Select **New → Data Source → PostgreSQL**.
3. Enter the hostname, database name, port, and read-only username listed above.
4. Enter the password provided by the team.
5. Configure SSL as required by Render.
6. Click **Test Connection** and confirm that the connection succeeds.

Once connected, the instructor can examine the database tables and execute SQL queries.

For example:

```sql
SELECT COUNT(*) AS total_vehicles
FROM public.vehicle;
```

Expected result: `30`

Another example:

```sql
SELECT COUNT(*) AS total_location_pings
FROM public.location_ping;
```

Expected result: `28041`

### Option 2: Validate Using Python

The instructor can use the provided `validate.py` script to compare the production database against the 11 official Parquet datasets.

Create a local `.env` file in the root project directory:

```dotenv
DATABASE_URL=postgresql://car_tracking_validator:YOUR_PASSWORD@YOUR_RENDER_HOST:5432/dbclass_6ipx?sslmode=require
DATA_DIR=./data
```

Replace the placeholders with the credentials supplied securely by the team.

Install the required Python dependencies and execute the following command from the project root:

```powershell
python .\ETL\validate.py --data .\data
```

Expected result:

```text
RESULT: PASS (0 warnings)
```

The validation script verifies the database structure, column types, record counts, data values, and PostGIS geometries against the provided datasets.

### Access Restrictions

The `car_tracking_validator` account has been configured with read-only privileges.

The account can execute SELECT queries but cannot insert, update, delete, or truncate records in the 11 project tables.

**Important:** The production database is already populated. The instructor should use `validate.py` to verify the existing database. To test data insertion using `main.py`, a separate empty PostgreSQL/PostGIS testing database should be used.

### Security

Database passwords are not stored in this repository. The instructor will receive the validator account password through a separate, secure communication channel.
