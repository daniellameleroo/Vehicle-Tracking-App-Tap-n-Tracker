from contextlib import contextmanager
from datetime import datetime, timezone
from threading import Lock

from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
from psycopg2 import sql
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


MAX_BIGINT = 2**63 - 1


# ==========================================
# PYDANTIC MODELS
# ==========================================

class VehicleAssignmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: int = Field(gt=0, le=MAX_BIGINT)
    driver_id: int = Field(gt=0, le=MAX_BIGINT)
    assigned_from: datetime
    assigned_to: datetime | None = None

    @field_validator("vehicle_id", "driver_id", mode="before")
    @classmethod
    def strict_ids(cls, value):
        if type(value) is not int:
            raise ValueError("id must be an integer")
        return value

    @field_validator("assigned_from", "assigned_to")
    @classmethod
    def require_timezone(cls, value):
        if value is not None:
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("timestamp must include a timezone")
        return value


class VehicleAssignmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: int | None = Field(default=None, gt=0, le=MAX_BIGINT)
    driver_id: int | None = Field(default=None, gt=0, le=MAX_BIGINT)
    assigned_from: datetime | None = None
    assigned_to: datetime | None = None

    @model_validator(mode="after")
    def validate_fields(self):
        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided"
            )

        return self

    @field_validator("vehicle_id", "driver_id", mode="before")
    @classmethod
    def strict_ids(cls, value):
        if value is not None and type(value) is not int:
            raise ValueError("id must be an integer")
        return value

    @field_validator("assigned_from", "assigned_to")
    @classmethod
    def require_timezone(cls, value):
        if value is not None:
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("timestamp must include a timezone")
        return value


class VehicleAssignment(BaseModel):
    assignment_id: int
    vehicle_id: int
    driver_id: int
    assigned_from: datetime
    assigned_to: datetime | None = None

    @field_serializer("assigned_from", "assigned_to")
    def serialize_timestamps(self, value):
        if value is None:
            return None

        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)

        return (
            value.astimezone(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        )


# ==========================================
# VEHICLE ASSIGNMENT DAO
# ==========================================

class VehicleAssignmentDAO:

    _pool = None
    _pool_lock = Lock()

    _ASSIGNMENT_COLUMNS = """
        assignment_id,
        vehicle_id,
        driver_id,
        assigned_from,
        assigned_to
    """

    def __init__(self):

        # Create the shared connection pool once
        with VehicleAssignmentDAO._pool_lock:
            if VehicleAssignmentDAO._pool is None:
                VehicleAssignmentDAO._pool = SimpleConnectionPool(
                    POOL_CONFIG["minconn"],
                    POOL_CONFIG["maxconn"],
                    **PG_DB_CONFIG
                )

        self.pool = VehicleAssignmentDAO._pool

    # ==========================================
    # CONNECTION MANAGEMENT
    # ==========================================

    @contextmanager
    def _cursor(self):

        with VehicleAssignmentDAO._pool_lock:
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

            with VehicleAssignmentDAO._pool_lock:
                self.pool.putconn(conn)

    # ==========================================
    # TIMESTAMP CONVERSION
    # ==========================================

    @staticmethod
    def utc_for_database(value):
        if value is None:
            return None

        # assigned_from and assigned_to store UTC as
        # TIMESTAMP WITHOUT TIME ZONE.
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc)
            value = value.replace(tzinfo=None)

        return value

    # ==========================================
    # CONVERT DATABASE ROW TO MODEL
    # ==========================================

    @staticmethod
    def _to_assignment(row):

        if row is None:
            return None

        return VehicleAssignment(
            assignment_id=row["assignment_id"],
            vehicle_id=row["vehicle_id"],
            driver_id=row["driver_id"],
            assigned_from=row["assigned_from"],
            assigned_to=row["assigned_to"]
        )

    # ==========================================
    # GET /api/v1/vehicle-assignments/{assignment_id}
    # ==========================================

    def get_assignment_by_id(self, assignment_id: int) -> VehicleAssignment | None:

        query = f"""
            SELECT {self._ASSIGNMENT_COLUMNS}
            FROM public.vehicle_assignment
            WHERE assignment_id = %s
        """

        with self._cursor() as cursor:
            cursor.execute(query, (assignment_id,))
            row = cursor.fetchone()

        return self._to_assignment(row)

    # ==========================================
    # GET /api/v1/vehicle-assignments
    # ==========================================

    def get_all_assignments(
        self,
        limit=20,
        offset=0,
        vehicle_id=None,
        driver_id=None,
        active=None
    ):

        conditions = []
        params = []

        # Filter by vehicle ID
        if vehicle_id is not None:
            conditions.append("vehicle_id = %s")
            params.append(vehicle_id)

        # Filter by driver ID
        if driver_id is not None:
            conditions.append("driver_id = %s")
            params.append(driver_id)

        # Active assignments have no end date
        if active is not None:
            if active:
                conditions.append("assigned_to IS NULL")
            else:
                conditions.append("assigned_to IS NOT NULL")

        # Combine optional filters
        where = ""
        if conditions:
            where = " WHERE " + " AND ".join(conditions)

        # Count all matching records before pagination
        count_query = """
            SELECT COUNT(*)
            FROM public.vehicle_assignment
        """ + where

        # Retrieve only the requested page
        select_query = f"""
            SELECT {self._ASSIGNMENT_COLUMNS}
            FROM public.vehicle_assignment
        """ + where + """
            ORDER BY assignment_id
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

        return {
            "items": [self._to_assignment(row) for row in rows],
            "limit": limit,
            "offset": offset,
            "count": total
        }

    # ==========================================
    # CHECK IF VEHICLE OR DRIVER EXISTS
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

    def driver_exists(self, driver_id: int) -> bool:

        query = """
            SELECT EXISTS(
                SELECT 1
                FROM public.driver
                WHERE driver_id = %s
            )
        """

        with self._cursor() as cursor:
            cursor.execute(query, (driver_id,))
            result = cursor.fetchone()

        return result[0]

    # ==========================================
    # POST /api/v1/vehicle-assignments
    # ==========================================

    def create_assignment(self, new_assignment: VehicleAssignmentCreate) -> VehicleAssignment:

        query = f"""
            INSERT INTO public.vehicle_assignment (
                vehicle_id,
                driver_id,
                assigned_from,
                assigned_to
            )
            VALUES (
                %(vehicle_id)s,
                %(driver_id)s,
                %(assigned_from)s,
                %(assigned_to)s
            )
            RETURNING {self._ASSIGNMENT_COLUMNS}
        """

        params = {
            "vehicle_id": new_assignment.vehicle_id,
            "driver_id": new_assignment.driver_id,
            "assigned_from": self.utc_for_database(new_assignment.assigned_from),
            "assigned_to": self.utc_for_database(new_assignment.assigned_to)
        }

        with self._cursor() as cursor:
            cursor.execute(query, params)
            row = cursor.fetchone()

        return self._to_assignment(row)

    # ==========================================
    # PUT /api/v1/vehicle-assignments/{assignment_id}
    # ==========================================

    def update_assignment(self, assignment_id: int, fields: dict) -> VehicleAssignment | None:

        # Only the columns the client sent are updated
        assignments = sql.SQL(", ").join(
            sql.SQL("{} = %s").format(sql.Identifier(column))
            for column in fields
        )

        query = sql.SQL(
            "UPDATE public.vehicle_assignment SET {} WHERE assignment_id = %s RETURNING "
            + self._ASSIGNMENT_COLUMNS
        ).format(assignments)

        params = [self.utc_for_database(value) if isinstance(value, datetime) else value
                  for value in fields.values()]

        with self._cursor() as cursor:
            cursor.execute(query, tuple(params + [assignment_id]))
            row = cursor.fetchone()

        return self._to_assignment(row)

    # ==========================================
    # DELETE /api/v1/vehicle-assignments/{assignment_id}
    # ==========================================

    def delete_assignment(self, assignment_id: int) -> bool:

        query = """
            DELETE FROM public.vehicle_assignment
            WHERE assignment_id = %s
            RETURNING assignment_id
        """

        with self._cursor() as cursor:
            cursor.execute(query, (assignment_id,))
            deleted = cursor.fetchone()

        return deleted is not None
