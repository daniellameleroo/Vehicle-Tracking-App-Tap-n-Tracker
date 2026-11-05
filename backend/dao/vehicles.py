from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
import psycopg2
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from datetime import datetime


class Vehicle(BaseModel):
    vehicle_id : Optional[int] | None = None
    vehicle_type_id : int
    vehicle_status_id : int
    plate_number : str
    make : Optional[str] | None = None
    model : Optional[str] | None = None
    year : int = Field(ge=1950, le=2100)
    created_at : Optional[datetime] | None = None # VALIDATE TIMESTAMP DATATYPE

    @field_validator("plate_number")
    @classmethod
    def validate_plate_number(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("plate_number cannot be empty")

        return value

    @field_validator("make", "model")
    @classmethod
    def trim_optional_text_fields(cls, value):
        if value is not None:
            return value.strip()
        
        return value


class VehicleDAO:
    def __init__(self):
        self.pool = SimpleConnectionPool(POOL_CONFIG["minconn"],
                                         POOL_CONFIG["maxconn"],
                                         **PG_DB_CONFIG)

    def vehicle_type_exists(self, vehicle_type_id):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select exists (select 1 from vehicle_type where vehicle_type_id = %s);
                """
        cursor.execute(query, str(vehicle_type_id))
        exists = cursor.fetchone()[0]
        cursor.close()
        self.pool.putconn(conn)

        return exists

    def vehicle_status_exists(self, vehicle_status_id):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select exists (select 1 from vehicle_status where vehicle_status_id = %s);
                """
        cursor.execute(query, str(vehicle_status_id))
        exists = cursor.fetchone()[0]
        cursor.close()
        self.pool.putconn(conn)

        return exists

    def validate_unique_plate_number(self, plate_number):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select exists (select 1 from vehicle where plate_number = %s);
                """
        cursor.execute(query, (plate_number,))
        exists = cursor.fetchone()[0]
        cursor.close()
        self.pool.putconn(conn)

        return exists


    def create_vehicle(self, new_vehicle: Vehicle) -> int:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                insert into
                vehicle (vehicle_type_id, vehicle_status_id, plate_number, make, model, year, created_at)
                values (%(vehicle_type_id)s, %(vehicle_status_id)s, %(plate_number)s, %(make)s, %(model)s, %(year)s, %(created_at)s)
                returning vehicle_id;
                """
        cursor.execute(query, new_vehicle.model_dump(exclude_none=True))
        vehicle_id = cursor.fetchone()[0]

        conn.commit()
        cursor.close()
        self.pool.putconn(conn)

        return vehicle_id

    def get_paginated_vehicles(self, limit: int, offset: int) -> list[Vehicle]:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select * from vehicle limit %(limit)s offset %(offset)s;
                """
        cursor.execute(query, {"limit": limit, "offset": offset})
        vehicles : list[Vehicle] = []
        for row in cursor:
            vehicles.append(Vehicle(**row))

        cursor.close()
        self.pool.putconn(conn)

        return vehicles

    def get_paginated_vehicles_by_status(self, limit: int, offset: int, status: str) -> list[Vehicle]:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select vehicle_id, plate_number, make, model, year, vehicle_type_id, vehicle.vehicle_status_id, created_at 
                from vehicle 
                inner join vehicle_status 
                on vehicle.vehicle_status_id = vehicle_status.vehicle_status_id 
                where vehicle_status.name = %(status)s 
                limit %(limit)s 
                offset %(offset)s;
                """
        cursor.execute(query, {"status": status, "limit": limit, "offset": offset})
        vehicles : list[Vehicle] = []
        for row in cursor:
            vehicles.append(Vehicle(**row))

        cursor.close()
        self.pool.putconn(conn)

        return vehicles

    def get_paginated_vehicles_by_plate(self, limit: int, offset: int, plate_number: str) -> list[Vehicle]:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select * from vehicle 
                where plate_number like '%%' || %(plate_number)s || '%%' 
                limit %(limit)s offset %(offset)s;
                """
        cursor.execute(query, {"plate_number": plate_number, "limit": limit, "offset": offset})
        vehicles : list[Vehicle] = []
        for row in cursor:
            vehicles.append(Vehicle(**row))

        cursor.close()
        self.pool.putconn(conn)

        return vehicles

    def get_paginated_vehicles_by_status_plate(self, limit: int, offset: int, plate_number: str, status: str) -> list[Vehicle]:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select vehicle_id, plate_number, make, model, year, vehicle_type_id, vehicle.vehicle_status_id, created_at 
                from vehicle 
                inner join vehicle_status 
                on vehicle.vehicle_status_id = vehicle_status.vehicle_status_id 
                where vehicle_status.name = %(status)s 
                and plate_number like '%%' || %(plate_number)s || '%%'
                limit %(limit)s 
                offset %(offset)s;
                """
        cursor.execute(query, {"status": status, "plate_number": plate_number, "limit": limit, "offset": offset})
        vehicles : list[Vehicle] = []
        for row in cursor:
            vehicles.append(Vehicle(**row))

        cursor.close()
        self.pool.putconn(conn)

        return vehicles

    def get_vehicle_by_id(self, vehicle_id) -> Optional[Vehicle]:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select * from vehicle where vehicle_id = %s;
                """
        cursor.execute(query, (vehicle_id,))
        vehicle = cursor.fetchone()

        cursor.close()
        self.pool.putconn(conn)

        return dict(vehicle) if vehicle is not None else None