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

class ParkingAreaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    capacity: int | None = Field(default=None, ge=0, le=2**63 - 1)
    geom: dict

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("name cannot be empty")

        return value

    @field_validator("capacity", mode="before")
    @classmethod
    def validate_capacity(cls, value):
        if value is not None and type(value) is not int:
            raise ValueError("capacity must be an integer")
        return value

    @field_validator("geom")
    @classmethod
    def validate_geom(cls, value):
        return GeometryUtils.validate_polygon(value)


class ParkingAreaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    capacity: int | None = Field(default=None, ge=0, le=2**63 - 1)
    geom: dict | None = None

    @model_validator(mode="after")
    def validate_patch(self):
        data = self.model_dump(exclude_unset=True)

        if not data:
            raise ValueError(
                "At least one field must be provided"
            )

        for field in ("name", "geom"):
            if field in data and data[field] is None:
                raise ValueError(f"{field} cannot be null")

        return self

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("name cannot be empty")

        return value

    @field_validator("capacity", mode="before")
    @classmethod
    def validate_capacity(cls, value):
        if value is not None and type(value) is not int:
            raise ValueError("capacity must be an integer")
        return value

    @field_validator("geom")
    @classmethod
    def validate_geom(cls, value):
        if value is None:
            raise ValueError("geom cannot be null")

        return GeometryUtils.validate_polygon(value)


class ParkingArea(BaseModel):
    parking_area_id: int
    name: str
    capacity: int | None = None
    geom: dict
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)

        return (
            value.astimezone(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )


# ==========================================
# PARKING AREA DAO
# ==========================================

class ParkingDAO:

    _pool = None
    _pool_lock = Lock()

    _PARKING_COLUMNS = """
        parking_area_id,
        name,
        capacity,
        ST_AsGeoJSON(geom) AS geom,
        created_at
    """

    def __init__(self):

        with ParkingDAO._pool_lock:
            if ParkingDAO._pool is None:
                ParkingDAO._pool = SimpleConnectionPool(
                    POOL_CONFIG["minconn"],
                    POOL_CONFIG["maxconn"],
                    **PG_DB_CONFIG
                )

        self.pool = ParkingDAO._pool

    # ==========================================
    # CONNECTION MANAGEMENT
    # ==========================================

    @contextmanager
    def _cursor(self):

        # SimpleConnectionPool is not thread-safe.
        # Hold the lock throughout the DB operation.
        with ParkingDAO._pool_lock:
            conn = self.pool.getconn()
            cursor = None

            try:
                cursor = conn.cursor(
                    cursor_factory=DictCursor
                )

                yield cursor
                conn.commit()

            except Exception:
                conn.rollback()
                raise

            finally:
                if cursor is not None:
                    cursor.close()

                self.pool.putconn(conn)

    # ==========================================
    # CONVERT DATABASE ROW TO PYDANTIC MODEL
    # ==========================================

    @staticmethod
    def _to_parking(row):

        if row is None:
            return None

        return ParkingArea(
            parking_area_id=row["parking_area_id"],
            name=row["name"],
            capacity=row["capacity"],
            geom=GeometryUtils.decode_geometry(
                row["geom"]
            ),
            created_at=row["created_at"]
        )

    # ==========================================
    # VALIDATE POLYGON USING POSTGIS
    # ==========================================

    @staticmethod
    def _check_polygon(cursor, geom_json):

        cursor.execute(
            """
            SELECT ST_IsValid(
                ST_SetSRID(
                    ST_GeomFromGeoJSON(%s),
                    4326
                )
            )
            """,
            (geom_json,)
        )

        if not cursor.fetchone()[0]:
            raise ValueError(
                "Polygon is not valid according to PostGIS"
            )

    # ==========================================
    # POST /api/v1/parking-areas
    # ==========================================

    def create_parking_area(
        self,
        new_parking: ParkingAreaCreate
    ) -> ParkingArea:

        data = new_parking.model_dump()

        data["geom"] = GeometryUtils.encode_geometry(
            data["geom"]
        )

        query = """
            INSERT INTO public.parking_area (
                name,
                capacity,
                geom,
                created_at
            )
            VALUES (
                %(name)s,
                %(capacity)s,
                ST_SetSRID(
                    ST_GeomFromGeoJSON(%(geom)s),
                    4326
                ),
                (now() AT TIME ZONE 'utc')
            )
            RETURNING parking_area_id
        """

        with self._cursor() as cursor:
            self._check_polygon(cursor, data["geom"])

            cursor.execute(query, data)
            parking_id = cursor.fetchone()[0]

        return self.get_parking_area_by_id(parking_id)

    # ==========================================
    # GET /api/v1/parking-areas
    # ==========================================

    def get_all_parking_areas(
        self,
        limit=20,
        offset=0,
        name=None,
        bbox=None
    ):

        conditions = []
        params = []

        if name is not None and name.strip():
            conditions.append("name ILIKE %s")
            params.append(f"%{name.strip()}%")

        if bbox is not None:
            conditions.append("""
                ST_Intersects(
                    geom,
                    ST_MakeEnvelope(%s, %s, %s, %s, 4326)
                )
            """)
            params.extend(bbox)

        where = ""
        if conditions:
            where = " WHERE " + " AND ".join(conditions)

        count_query = """
            SELECT COUNT(*)
            FROM public.parking_area
        """ + where

        select_query = """
            SELECT
                parking_area_id,
                name,
                capacity,
                created_at
            FROM public.parking_area
        """ + where + """
            ORDER BY parking_area_id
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

        items = []

        for row in rows:
            created_at = row["created_at"]

            if created_at.tzinfo is None:
                created_at = created_at.replace(
                    tzinfo=timezone.utc
                )

            created_at = (
                created_at.astimezone(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z")
            )

            items.append({
                "parking_area_id": row["parking_area_id"],
                "name": row["name"],
                "capacity": row["capacity"],
                "created_at": created_at
            })

        return {
            "items": items,
            "limit": limit,
            "offset": offset,
            "count": total
        }

    # ==========================================
    # GET /api/v1/parking-areas/{parking_area_id}
    # ==========================================

    def get_parking_area_by_id(
        self,
        parking_area_id: int
    ) -> ParkingArea | None:

        query = f"""
            SELECT {self._PARKING_COLUMNS}
            FROM public.parking_area
            WHERE parking_area_id = %s
        """

        with self._cursor() as cursor:
            cursor.execute(
                query,
                (parking_area_id,)
            )
            row = cursor.fetchone()

        return self._to_parking(row)

    # ==========================================
    # PUT /api/v1/parking-areas/{parking_area_id}
    # ==========================================

    def update_parking_area(
        self,
        parking_area_id: int,
        parking_data: ParkingAreaUpdate
    ) -> ParkingArea | None:

        data = parking_data.model_dump(
            exclude_unset=True
        )

        allowed = {
            "name": "name = %s",
            "capacity": "capacity = %s",
            "geom": """
                geom = ST_SetSRID(
                    ST_GeomFromGeoJSON(%s),
                    4326
                )
            """
        }

        assignments = []
        params = []

        for field, value in data.items():

            if field not in allowed:
                continue

            assignments.append(allowed[field])

            if field == "geom":
                value = GeometryUtils.encode_geometry(
                    value
                )

            params.append(value)

        if not assignments:
            raise ValueError("No fields to update")

        params.append(parking_area_id)

        query = f"""
            UPDATE public.parking_area
            SET {", ".join(assignments)}
            WHERE parking_area_id = %s
            RETURNING parking_area_id
        """

        with self._cursor() as cursor:

            if "geom" in data:
                geom_json = GeometryUtils.encode_geometry(
                    data["geom"]
                )
                self._check_polygon(cursor, geom_json)

            cursor.execute(
                query,
                tuple(params)
            )
            row = cursor.fetchone()

        if row is None:
            return None

        return self.get_parking_area_by_id(row[0])

    # ==========================================
    # DELETE /api/v1/parking-areas/{parking_area_id}
    # ==========================================

    def delete_parking_area(
        self,
        parking_area_id: int
    ) -> bool:

        query = """
            DELETE FROM public.parking_area
            WHERE parking_area_id = %s
            RETURNING parking_area_id
        """

        with self._cursor() as cursor:
            cursor.execute(
                query,
                (parking_area_id,)
            )
            row = cursor.fetchone()

        return row is not None
