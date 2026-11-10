from contextlib import contextmanager
from datetime import datetime
from threading import Lock
from typing import Literal

from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from pydantic import BaseModel, Field, field_validator, field_serializer
from utils.utils import format_rfc3339

# Temporary location of the global geometry module.
# Update this import when the team decides its final location.
from utils.geometry import GeometryUtils


# ==========================================
# PYDANTIC MODELS
# ==========================================

class Road(BaseModel):
    road_id: int | None = None
    name: str = Field(min_length=1)
    speed_limit_kph: int | None = Field(default=None, ge=0)
    is_oneway: bool = False
    direction: Literal["both", "forward"] = "both"
    geom: dict
    created_at: datetime | None = None

    @field_serializer("created_at")
    def serialize_created_at(self, value):
        return format_rfc3339(value) if value is not None else None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        if not value.strip():
            raise ValueError("name cannot be empty")
        return value

    @field_validator("geom")
    @classmethod
    def validate_geometry(cls, value):
        return GeometryUtils.validate_linestring(value)


class RoadUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    speed_limit_kph: int | None = Field(default=None, ge=0)
    is_oneway: bool | None = None
    direction: Literal["both", "forward"] | None = None
    geom: dict | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        if value is not None and not value.strip():
            raise ValueError("name cannot be empty")
        return value

    @field_validator("geom")
    @classmethod
    def validate_geometry(cls, value):
        if value is None:
            raise ValueError("geom cannot be null")
        return GeometryUtils.validate_linestring(value)


# ==========================================
# ROAD DAO
# ==========================================

class RoadDAO:

    # Shared database connection pool
    _pool = None
    _pool_lock = Lock()

    _FULL_ROAD_COLUMNS = """
        road_id,
        name,
        speed_limit_kph,
        is_oneway,
        direction,
        ST_AsGeoJSON(geom) AS geom,
        created_at
    """

    def __init__(self):
        # Initialize the shared pool only once.
        with RoadDAO._pool_lock:
            if RoadDAO._pool is None:
                RoadDAO._pool = SimpleConnectionPool(
                    POOL_CONFIG["minconn"],
                    POOL_CONFIG["maxconn"],
                    **PG_DB_CONFIG
                )

        self.pool = RoadDAO._pool

    # ==========================================
    # CONNECTION MANAGEMENT
    # ==========================================

    @contextmanager
    def _cursor(self):
        # SimpleConnectionPool is not thread-safe.
        # Protect connection checkout and return.
        with RoadDAO._pool_lock:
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

            with RoadDAO._pool_lock:
                self.pool.putconn(conn)

    # ==========================================
    # CONVERT DATABASE ROW TO MODEL
    # ==========================================

    @staticmethod
    def _full_road(row):
        if row is None:
            return None

        return Road(
            road_id=row["road_id"],
            name=row["name"],
            speed_limit_kph=row["speed_limit_kph"],
            is_oneway=row["is_oneway"],
            direction=row["direction"],
            geom=GeometryUtils.decode_geometry(row["geom"]),
            created_at=row["created_at"]
        )

    # ==========================================
    # GET ROAD BY ID
    # ==========================================

    def get_road_by_id(self, road_id: int) -> Road | None:

        query = f"""
            SELECT {self._FULL_ROAD_COLUMNS}
            FROM public.road_segment
            WHERE road_id = %s
        """

        with self._cursor() as cursor:
            cursor.execute(query, (road_id,))
            row = cursor.fetchone()

        return self._full_road(row)

    # ==========================================
    # FILTER ROADS
    # ==========================================

    def _filtered_roads(
        self,
        limit,
        offset,
        name,
        min_speed_kph,
        max_speed_kph,
        bbox=None,
        *,
        geojson=False
    ):

        conditions = []
        params = []

        if name:
            conditions.append("name ILIKE %s")
            params.append(f"%{name}%")

        if min_speed_kph is not None:
            conditions.append("speed_limit_kph >= %s")
            params.append(min_speed_kph)

        if max_speed_kph is not None:
            conditions.append("speed_limit_kph <= %s")
            params.append(max_speed_kph)

        if bbox is not None:
            if geojson:
                raise ValueError(
                    "GeoJSON endpoint does not accept bbox"
                )

            conditions.append("""
                ST_Intersects(
                    geom,
                    ST_MakeEnvelope(%s, %s, %s, %s, 4326)
                )
            """)

            params.extend(bbox)

        where = (
            " WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        columns = (
            self._FULL_ROAD_COLUMNS
            if geojson else
            "road_id, name, speed_limit_kph, created_at"
        )

        with self._cursor() as cursor:

            cursor.execute(
                "SELECT COUNT(*) FROM public.road_segment" + where,
                tuple(params)
            )
            total = cursor.fetchone()[0]

            query = (
                "SELECT " + columns +
                " FROM public.road_segment" +
                where +
                " ORDER BY road_id LIMIT %s OFFSET %s"
            )

            cursor.execute(
                query,
                tuple(params + [limit, offset])
            )

            rows = cursor.fetchall()

        return rows, total

    # ==========================================
    # GET ALL ROADS
    # ==========================================

    def get_all_roads(
        self,
        limit=20,
        offset=0,
        name=None,
        min_speed_kph=None,
        max_speed_kph=None,
        bbox=None
    ):

        rows, total = self._filtered_roads(
            limit,
            offset,
            name,
            min_speed_kph,
            max_speed_kph,
            bbox
        )

        return {
            "items": [
                {
                    "road_id": row["road_id"],
                    "name": row["name"],
                    "speed_limit_kph": row["speed_limit_kph"],
                    "created_at": (
                        format_rfc3339(row["created_at"])
                        if row["created_at"] else None
                    )
                }
                for row in rows
            ],
            "limit": limit,
            "offset": offset,
            "count": total
        }

    # ==========================================
    # POST / CREATE ROAD
    # ==========================================

    def create_road(self, new_road: Road) -> Road:

        query = """
            INSERT INTO public.road_segment (
                name,
                speed_limit_kph,
                is_oneway,
                direction,
                geom,
                created_at
            )
            VALUES (
                %(name)s,
                %(speed_limit_kph)s,
                %(is_oneway)s,
                %(direction)s,
                ST_SetSRID(
                    ST_GeomFromGeoJSON(%(geom)s),
                    4326
                ),
                CURRENT_TIMESTAMP
            )
            RETURNING road_id
        """

        data = new_road.model_dump(
            exclude={"road_id", "created_at"}
        )

        data["geom"] = GeometryUtils.encode_geometry(
            data["geom"]
        )

        with self._cursor() as cursor:
            cursor.execute(query, data)
            road_id = cursor.fetchone()[0]

        return self.get_road_by_id(road_id)

    # ==========================================
    # PUT / UPDATE ROAD
    # ==========================================

    def update_road(
        self,
        road_id: int,
        road_data: RoadUpdate
    ) -> Road | None:

        data = road_data.model_dump(exclude_unset=True)

        allowed = {
            "name": "name = %s",
            "speed_limit_kph": "speed_limit_kph = %s",
            "is_oneway": "is_oneway = %s",
            "direction": "direction = %s",
            "geom": """
                geom = ST_SetSRID(
                    ST_GeomFromGeoJSON(%s),
                    4326
                )
            """
        }

        updates = []
        params = []

        for field, value in data.items():

            if field not in allowed:
                continue

            updates.append(allowed[field])

            if field == "geom":
                params.append(
                    GeometryUtils.encode_geometry(value)
                )
            else:
                params.append(value)

        if not updates:
            raise ValueError("No fields to update")

        params.append(road_id)

        query = f"""
            UPDATE public.road_segment
            SET {", ".join(updates)}
            WHERE road_id = %s
            RETURNING road_id
        """

        with self._cursor() as cursor:
            cursor.execute(query, tuple(params))
            result = cursor.fetchone()

        if result is None:
            return None

        return self.get_road_by_id(road_id)

    # ==========================================
    # DELETE ROAD
    # ==========================================

    def delete_road(self, road_id: int) -> bool:

        query = """
            DELETE FROM public.road_segment
            WHERE road_id = %s
            RETURNING road_id
        """

        with self._cursor() as cursor:
            cursor.execute(query, (road_id,))
            result = cursor.fetchone()

        return result is not None

    # ==========================================
    # GET ROADS AS GEOJSON
    # ==========================================

    def get_roads_geojson(
        self,
        limit=15000,
        offset=0,
        name=None,
        min_speed_kph=None,
        max_speed_kph=None
    ):

        rows, total = self._filtered_roads(
            limit,
            offset,
            name,
            min_speed_kph,
            max_speed_kph,
            geojson=True
        )

        return {
            "type": "FeatureCollection",
            "count": total,
            "limit": limit,
            "offset": offset,
            "features": [
                {
                    "type": "Feature",
                    "geometry": GeometryUtils.decode_geometry(
                        row["geom"]
                    ),
                    "properties": {
                        "road_id": row["road_id"],
                        "name": row["name"],
                        "speed_limit_kph": row["speed_limit_kph"],
                        "is_oneway": row["is_oneway"],
                        "direction": row["direction"],
                        "created_at": (
                            format_rfc3339(row["created_at"])
                            if row["created_at"] else None
                        )
                    }
                }
                for row in rows
            ]
        }
