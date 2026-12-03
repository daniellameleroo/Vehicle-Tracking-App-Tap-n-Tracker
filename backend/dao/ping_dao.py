from contextlib import contextmanager
from datetime import datetime, timezone
from threading import Lock

from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
    field_serializer
)

from utils.geometry import GeometryUtils


# ==========================================
# PYDANTIC MODELS
# ==========================================

class PingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: int = Field(gt=0)
    ts: datetime
    geom: dict
    speed_kph: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    heading_deg: float | None = Field(
        default=None,
        ge=0,
        lt=360,
        allow_inf_nan=False
    )

    @field_validator("vehicle_id", mode="before")
    @classmethod
    def strict_vehicle_id(cls, value):
        if type(value) is not int:
            raise ValueError("vehicle_id must be an integer")
        return value

    @field_validator("speed_kph", "heading_deg", mode="before")
    @classmethod
    def reject_boolean_numbers(cls, value):
        if isinstance(value, bool):
            raise ValueError("Expected a numeric value")
        return value

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("ts must include a timezone")
        return value

    @field_validator("geom")
    @classmethod
    def validate_geom(cls, value):
        return GeometryUtils.validate_point(value)


class PingUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: int | None = Field(default=None, gt=0)
    ts: datetime | None = None
    geom: dict | None = None
    speed_kph: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False
    )
    heading_deg: float | None = Field(
        default=None,
        ge=0,
        lt=360,
        allow_inf_nan=False
    )

    @model_validator(mode="after")
    def validate_fields(self):
        values = self.model_dump(exclude_unset=True)

        if not values:
            raise ValueError(
                "At least one field must be provided"
            )

        for key in ("vehicle_id", "ts", "geom", "speed_kph"):
            if key in values and values[key] is None:
                raise ValueError(f"{key} cannot be null")

        return self

    @field_validator("vehicle_id", mode="before")
    @classmethod
    def strict_vehicle_id(cls, value):
        if value is not None and type(value) is not int:
            raise ValueError("vehicle_id must be an integer")
        return value

    @field_validator("speed_kph", "heading_deg", mode="before")
    @classmethod
    def reject_boolean_numbers(cls, value):
        if isinstance(value, bool):
            raise ValueError("Expected a numeric value")
        return value

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value):
        if value is not None:
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("ts must include a timezone")
        return value

    @field_validator("geom")
    @classmethod
    def validate_geom(cls, value):
        if value is None:
            raise ValueError("geom cannot be null")
        return GeometryUtils.validate_point(value)


class Ping(BaseModel):
    ping_id: int
    vehicle_id: int
    ts: datetime
    geom: dict
    speed_kph: float | None = None
    heading_deg: float | None = None

    @field_serializer("ts")
    def serialize_ts(self, value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)

        return (
            value.astimezone(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )


# ==========================================
# PING DAO
# ==========================================

class PingDAO:

    _pool = None
    _pool_lock = Lock()

    _PING_COLUMNS = """
        ping_id,
        vehicle_id,
        ts,
        ST_AsGeoJSON(geom) AS geom,
        speed_kph,
        heading_deg
    """

    def __init__(self):

        # Create the shared connection pool once
        with PingDAO._pool_lock:
            if PingDAO._pool is None:
                PingDAO._pool = SimpleConnectionPool(
                    POOL_CONFIG["minconn"],
                    POOL_CONFIG["maxconn"],
                    **PG_DB_CONFIG
                )

        self.pool = PingDAO._pool

    # ==========================================
    # CONNECTION MANAGEMENT
    # ==========================================

    @contextmanager
    def _cursor(self):

        with PingDAO._pool_lock:
            conn = self.pool.getconn()

        cursor = None

        try:
            cursor = conn.cursor(cursor_factory=DictCursor)

            yield cursor

            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            if cursor is not None:
                cursor.close()

            with PingDAO._pool_lock:
                self.pool.putconn(conn)

    # ==========================================
    # TIMESTAMP CONVERSION
    # ==========================================

    @staticmethod
    def _utc_for_database(value):
        if value is None:
            return None

        # The existing ts column stores UTC as
        # TIMESTAMP WITHOUT TIME ZONE.
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc)
            value = value.replace(tzinfo=None)

        return value

    # ==========================================
    # CONVERT DATABASE ROW TO MODEL
    # ==========================================

    @staticmethod
    def _to_ping(row):

        if row is None:
            return None

        return Ping(
            ping_id=row["ping_id"],
            vehicle_id=row["vehicle_id"],
            ts=row["ts"],
            geom=GeometryUtils.decode_geometry(row["geom"]),
            speed_kph=row["speed_kph"],
            heading_deg=row["heading_deg"]
        )

    # ==========================================
    # GET /api/v1/location-pings/{ping_id}
    # ==========================================

    def get_ping_by_id(self, ping_id: int) -> Ping | None:

        query = f"""
            SELECT {self._PING_COLUMNS}
            FROM public.location_ping
            WHERE ping_id = %s
        """

        with self._cursor() as cursor:
            cursor.execute(query, (ping_id,))
            row = cursor.fetchone()

        return self._to_ping(row)

   
    # ==========================================
    # GET /api/v1/location-pings
    # ==========================================
    def get_all_pings(
        self,
        limit=100,
        offset=0,
        vehicle_id=None,
        from_ts=None,
        to_ts=None,
        bbox=None
    ):

        conditions = []
        params = []

        # Filter by vehicle ID
        if vehicle_id is not None:
            conditions.append("vehicle_id = %s")
            params.append(vehicle_id)

        # Filter by starting timestamp
        if from_ts is not None:
            conditions.append("ts >= %s")
            params.append(
                self._utc_for_database(from_ts)
            )

        # Filter by ending timestamp
        if to_ts is not None:
            conditions.append("ts <= %s")
            params.append(
                self._utc_for_database(to_ts)
            )

        # Filter by bounding box
        if bbox is not None:
            conditions.append("""
                ST_Intersects(
                    geom,
                    ST_MakeEnvelope(%s, %s, %s, %s, 4326)
                )
            """)
            params.extend(bbox)

        # Combine optional filters
        where = ""
        if conditions:
            where = " WHERE " + " AND ".join(conditions)

        # Count all matching records before pagination
        count_query = """
            SELECT COUNT(*)
            FROM public.location_ping
        """ + where

        # Retrieve only the requested page
        select_query = """
            SELECT
                ping_id,
                vehicle_id,
                ts,
                speed_kph,
                heading_deg
            FROM public.location_ping
        """ + where + """
            ORDER BY ping_id
            LIMIT %s OFFSET %s
        """

        with self._cursor() as cursor:

            cursor.execute(count_query, tuple(params))
            total = cursor.fetchone()[0]

            cursor.execute(
                select_query,
                tuple(params + [limit, offset])
            )
            rows = cursor.fetchall()

        # Return the required paginated response
        items = []

        for row in rows:
            # Serialize UTC timestamps using the Ping model
            # without requiring geometry conversion for this list.
            ts = row["ts"]

            if ts is not None:
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)

                ts = (
                    ts.astimezone(timezone.utc)
                    .isoformat()
                    .replace("+00:00", "Z")
                )

            items.append({
                "ping_id": row["ping_id"],
                "vehicle_id": row["vehicle_id"],
                "ts": ts,
                "speed_kph": row["speed_kph"],
                "heading_deg": row["heading_deg"]
            })

        return {
            "items": items,
            "limit": limit,
            "offset": offset,
            "count": total
        }

    # ==========================================
    # GET /api/v1/vehicles/{vehicle_id}/pings
    # ==========================================
    def get_vehicle_pings(self, vehicle_id, limit=100, offset=0, from_ts=None, to_ts=None):

        conditions = ["vehicle_id = %s"]
        params = [vehicle_id]

        if from_ts is not None:
            conditions.append("ts >= %s")
            params.append(self._utc_for_database(from_ts))

        if to_ts is not None:
            conditions.append("ts <= %s")
            params.append(self._utc_for_database(to_ts))

        where = " WHERE " + " AND ".join(conditions)

        count_query = "SELECT COUNT(*) FROM public.location_ping" + where
        select_query = f"""
            SELECT {self._PING_COLUMNS}
            FROM public.location_ping
        """ + where + """
            ORDER BY ts, ping_id
            LIMIT %s OFFSET %s
        """

        with self._cursor() as cursor:
            cursor.execute(count_query, tuple(params))
            total = cursor.fetchone()[0]
            cursor.execute(select_query, tuple(params + [limit, offset]))
            rows = cursor.fetchall()

        items = []
        for row in rows:
            ping = self._to_ping(row).model_dump(mode="json")
            items.append({
                "ping_id": ping["ping_id"],
                "ts": ping["ts"],
                "geom": ping["geom"],
                "speed_kph": ping["speed_kph"],
                "heading_deg": ping["heading_deg"]
            })

        return {
            "vehicle_id": vehicle_id,
            "items": items,
            "limit": limit,
            "offset": offset,
            "count": total
        }

    # ==========================================
    # CHECK IF VEHICLE EXISTS
    # ==========================================

    def vehicle_exists(self, vehicle_id: int) -> bool:

        query = """
            SELECT EXISTS(
                SELECT 1
                FROM public.vehicle
                WHERE vehicle_id = %s
            )
        """

        with self._cursor() as cursor:
            cursor.execute(query, (vehicle_id,))
            result = cursor.fetchone()

        return result[0]

    # ==========================================
    # POST /api/v1/location-pings
    # ==========================================

    def create_ping(self, new_ping: PingCreate) -> Ping:

        query = """
            INSERT INTO public.location_ping (
                vehicle_id,
                ts,
                geom,
                speed_kph,
                heading_deg
            )
            VALUES (
                %(vehicle_id)s,
                %(ts)s,
                ST_SetSRID(
                    ST_GeomFromGeoJSON(%(geom)s),
                    4326
                ),
                %(speed_kph)s,
                %(heading_deg)s
            )
            RETURNING ping_id
        """

        data = new_ping.model_dump()

        data["ts"] = self._utc_for_database(
            data["ts"]
        )

        data["geom"] = GeometryUtils.encode_geometry(
            data["geom"]
        )

        with self._cursor() as cursor:
            cursor.execute(query, data)
            ping_id = cursor.fetchone()[0]

        return self.get_ping_by_id(ping_id)

    # ==========================================
    # PUT /api/v1/location-pings/{ping_id}
    # ==========================================

    def update_ping(
        self,
        ping_id: int,
        ping_data: PingUpdate
    ) -> Ping | None:

        data = ping_data.model_dump(
            exclude_unset=True
        )

        allowed = {
            "vehicle_id": "vehicle_id = %s",
            "ts": "ts = %s",
            "geom": """
                geom = ST_SetSRID(
                    ST_GeomFromGeoJSON(%s),
                    4326
                )
            """,
            "speed_kph": "speed_kph = %s",
            "heading_deg": "heading_deg = %s"
        }

        assignments = []
        params = []

        for field, value in data.items():

            if field not in allowed:
                continue

            assignments.append(allowed[field])

            if field == "geom":
                value = GeometryUtils.encode_geometry(value)

            elif field == "ts":
                value = self._utc_for_database(value)

            params.append(value)

        if not assignments:
            raise ValueError("No fields to update")

        params.append(ping_id)

        query = f"""
            UPDATE public.location_ping
            SET {", ".join(assignments)}
            WHERE ping_id = %s
            RETURNING ping_id
        """

        with self._cursor() as cursor:
            cursor.execute(query, tuple(params))
            row = cursor.fetchone()

        if row is None:
            return None

        return self.get_ping_by_id(row[0])

    # ==========================================
    # DELETE /api/v1/location-pings/{ping_id}
    # ==========================================

    def delete_ping(self, ping_id: int) -> bool:

        query = """
            DELETE FROM public.location_ping
            WHERE ping_id = %s
            RETURNING ping_id
        """

        with self._cursor() as cursor:
            cursor.execute(query, (ping_id,))
            row = cursor.fetchone()

        return row is not None

    def get_daily_ping_count(self):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select date_trunc('day', ts) as day, count(ping_id) as count from location_ping group by day order by day;
                """
        cursor.execute(query)
        result = cursor.fetchall()

        cursor.close()
        self.pool.putconn(conn)

        formatted_result = []
        for row in result:
            item = dict(row)
            formatted_result.append(item)

        return formatted_result
 # ==========================================
    # GET /api/v1/location-pings/latest
    # ==========================================

    def get_latest_pings(self, bbox=None):
        """
        Return the latest ping for each vehicle.
        Apply bbox only after selecting the latest pings.
        """

        query = """
            SELECT
                latest.ping_id,
                latest.vehicle_id,
                v.plate_number,
                latest.ts,
                latest.speed_kph,
                ST_AsGeoJSON(latest.geom) AS geom
            FROM (
                SELECT DISTINCT ON (vehicle_id)
                    ping_id,
                    vehicle_id,
                    ts,
                    speed_kph,
                    geom
                FROM public.location_ping
                ORDER BY
                    vehicle_id,
                    ts DESC NULLS LAST,
                    ping_id DESC
            ) AS latest
            JOIN public.vehicle AS v
                ON v.vehicle_id = latest.vehicle_id
        """

        params = []

        if bbox is not None:
            query += """
                WHERE ST_Intersects(
                    latest.geom,
                    ST_MakeEnvelope(
                        %s, %s, %s, %s, 4326
                    )
                )
            """
            params.extend(bbox)

        query += " ORDER BY latest.vehicle_id"

        with self._cursor() as cursor:
            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()

        items = []

        for row in rows:
            ts = row["ts"]

            if ts is not None:
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)

                ts = (
                    ts.astimezone(timezone.utc)
                    .isoformat()
                    .replace("+00:00", "Z")
                )

            items.append({
                "vehicle_id": row["vehicle_id"],
                "plate_number": row["plate_number"],
                "ping_id": row["ping_id"],
                "ts": ts,
                "speed_kph": row["speed_kph"],
                "geom": GeometryUtils.decode_geometry(
                    row["geom"]
                )
            })

        return {
            "items": items,
            "count": len(items)
        }

