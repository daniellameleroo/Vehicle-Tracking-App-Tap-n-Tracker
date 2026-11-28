# Database Changelog

Changes made to the Phase I database (PostgreSQL 17 + PostGIS). The Phase I data itself is not modified.

| # | File | Phase | Change |
| --- | --- | --- | --- |
| 001 | `backend/migrations/001_identity_and_uniques.sql` | II | Primary keys of `vehicle`, `road_segment`, `parking_area`, `location_ping`, `trip`, `driver` and `vehicle_assignment` become identity columns, each starting at `max(id) + 1`. Adds unique constraints on `vehicle.plate_number` and `driver.license_number`. |
| 002 | `backend/migrations/002_users.sql` | III | New table `users` for sign-up and login. |

## 002 – `users` table

| Column | Type | Notes |
| --- | --- | --- |
| `user_id` | bigint | Primary key, generated automatically |
| `username` | text | Required, unique |
| `password_hash` | text | Required. Only the hash is stored, never the plain password |
| `created_at` | timestamp | UTC, set automatically |

## How to run a migration

Local Docker:

```bash
docker compose exec -T db psql -U postgres -d car_tracking -v ON_ERROR_STOP=1 < backend/migrations/002_users.sql
```

Render (use the External Database URL, never commit it):

```bash
docker compose exec -T db psql "$RENDER_DATABASE_URL" -v ON_ERROR_STOP=1 < backend/migrations/002_users.sql
```

Both migrations can be run more than once without changing existing data.
