from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
import psycopg2
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from datetime import datetime
from utils.utils import format_geojson, format_rfc3339


class Vehicle(BaseModel):
    vehicle_id : Optional[int] | None = None
    vehicle_type_id : int
    vehicle_status_id : int
    plate_number : str
    make : Optional[str] | None = None
    model : Optional[str] | None = None
    year : int = Field(ge=1950, le=2100)
    created_at : Optional[datetime] | None = None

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


class UpdateVehicle(BaseModel):
    vehicle_id : Optional[int] | None = None
    vehicle_type_id : Optional[int] | None = None
    vehicle_status_id : Optional[int] | None = None
    plate_number : Optional[str] | None = None
    make : Optional[str] | None = None
    model : Optional[str] | None = None
    year : Optional[int] | None = Field(default=None, ge=1950, le=2100)
    created_at : Optional[datetime] | None = None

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
        cursor.execute(query, (str(vehicle_type_id),))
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
        cursor.execute(query, (str(vehicle_status_id),))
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
        cursor.execute(query, new_vehicle.model_dump())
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
        cursor.execute("select count(*) from vehicle;")
        count = cursor.fetchone()[0]
        cursor.execute(query, {"limit": limit, "offset": offset})
        vehicles : list[Vehicle] = []
        for row in cursor:
            vehicles.append(Vehicle(**row))

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": vehicles,
            "limit": limit,
            "offset": offset,
            "count": count
        }

        return result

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
        cursor.execute("""
                select count(*) from vehicle
                inner join vehicle_status
                on vehicle.vehicle_status_id = vehicle_status.vehicle_status_id
                where vehicle_status.name = %(status)s;
                """, {"status": status})
        count = cursor.fetchone()[0]
        cursor.execute(query, {"status": status, "limit": limit, "offset": offset})
        vehicles : list[Vehicle] = []
        for row in cursor:
            vehicles.append(Vehicle(**row))

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": vehicles,
            "limit": limit,
            "offset": offset,
            "count": count,
            "status filter": status
        }

        return result

    def get_paginated_vehicles_by_plate(self, limit: int, offset: int, plate_number: str) -> list[Vehicle]:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select * from vehicle 
                where plate_number like '%%' || %(plate_number)s || '%%' 
                limit %(limit)s offset %(offset)s;
                """
        cursor.execute("""
                select count(*) from vehicle
                where plate_number like '%%' || %(plate_number)s || '%%';
                """, {"plate_number": plate_number})
        count = cursor.fetchone()[0]
        cursor.execute(query, {"plate_number": plate_number, "limit": limit, "offset": offset})
        vehicles : list[Vehicle] = []
        for row in cursor:
            vehicles.append(Vehicle(**row))

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": vehicles,
            "limit": limit,
            "offset": offset,
            "count": count,
            "plate number filter": plate_number
        }

        return result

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
        cursor.execute("""
                select count(*) from vehicle
                inner join vehicle_status
                on vehicle.vehicle_status_id = vehicle_status.vehicle_status_id
                where vehicle_status.name = %(status)s
                and plate_number like '%%' || %(plate_number)s || '%%';
                """, {"status": status, "plate_number": plate_number})
        count = cursor.fetchone()[0]
        cursor.execute(query, {"status": status, "plate_number": plate_number, "limit": limit, "offset": offset})
        vehicles : list[Vehicle] = []
        for row in cursor:
            vehicles.append(Vehicle(**row))

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": vehicles,
            "limit": limit,
            "offset": offset,
            "count": count,
            "plate number filter": plate_number,
            "status filter": status
        }

        return result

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

    def update_vehicle(self, vehicle_id: int, vehicle_data: UpdateVehicle) -> UpdateVehicle:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        update_fields: list[str] = []
        update_values = {}
        if vehicle_data.plate_number is not None:
            update_fields.append("plate_number = %(plate_number)s")
            update_values["plate_number"] = vehicle_data.plate_number
        if vehicle_data.make is not None:
            update_fields.append("make = %(make)s")
            update_values["make"] = vehicle_data.make
        if vehicle_data.model is not None:
            update_fields.append("model = %(model)s")
            update_values["model"] = vehicle_data.model
        if vehicle_data.year is not None:
            update_fields.append("year = %(year)s")
            update_values["year"] = vehicle_data.year
        if vehicle_data.vehicle_type_id is not None:
            update_fields.append("vehicle_type_id = %(vehicle_type_id)s")
            update_values["vehicle_type_id"] = vehicle_data.vehicle_type_id
        if vehicle_data.vehicle_status_id is not None:
            update_fields.append("vehicle_status_id = %(vehicle_status_id)s")
            update_values["vehicle_status_id"] = vehicle_data.vehicle_status_id

        update_fields_str = ", ".join(update_fields)

        if not update_fields:
            cursor.close()
            self.pool.putconn(conn)
            return None

        update_values["vehicle_id"] = vehicle_id
        
        query = f"""
                update vehicle
                set {update_fields_str}
                where vehicle_id = %(vehicle_id)s
                returning *;
                """
        cursor.execute(query, update_values)
        updated_vehicle = cursor.fetchone()
        conn.commit()
        
        cursor.close()
        self.pool.putconn(conn)
        
        return dict(updated_vehicle) if updated_vehicle is not None else None

    def delete_vehicle(self, vehicle_id: int):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                delete from vehicle where vehicle_id = %s;
                """
        cursor.execute(query, (vehicle_id,))
        rows = cursor.rowcount
        conn.commit()

        cursor.close()
        self.pool.putconn(conn)

        return rows == 1

    def get_vehicle_current_location(self, vehicle_id: int):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select 
                    v.vehicle_id, v.plate_number, vs.name as status, vk.name as vehicle_kind, ft.name as fuel_type, vt.emissions_rating, 
                    lp.ts as last_ts, ST_AsGeoJSON(lp.geom) as last_geom, lp.speed_kph, lp.heading_deg
                from vehicle as v
                inner join vehicle_status as vs on v.vehicle_status_id = vs.vehicle_status_id
                inner join vehicle_type as vt on v.vehicle_type_id = vt.vehicle_type_id
                inner join vehicle_kind as vk on vt.vehicle_kind_id = vk.vehicle_kind_id
                inner join fuel_type as ft on vt.fuel_type_id = ft.fuel_type_id
                inner join location_ping as lp on v.vehicle_id = lp.vehicle_id
                where v.vehicle_id = %s
                order by lp.ts desc
                limit 1;
                """
        cursor.execute(query, (vehicle_id,))
        vehicle = cursor.fetchone()

        cursor.close()
        self.pool.putconn(conn)

        return dict(vehicle) if vehicle is not None else None

    def get_vehicle_breadcrumbs(self, vehicle_id, start_ts, end_ts):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                select lp.ping_id, lp.ts, ST_AsGeoJSON(lp.geom) as geometry, lp.speed_kph, lp.heading_deg, t.trip_id
                from location_ping as lp
                left join trip as t on t.vehicle_id = lp.vehicle_id and lp.ts between t.start_ts and t.end_ts
                where lp.vehicle_id = %(vehicle_id)s and lp.ts between %(start_ts)s and %(end_ts)s
                order by lp.ts;
                """
        cursor.execute(query, {"vehicle_id": vehicle_id, "start_ts": start_ts, "end_ts": end_ts})
        breadcrumbs = cursor.fetchall()

        cursor.close()
        self.pool.putconn(conn)

        result = []
        for row in breadcrumbs:
            item = dict(row)
            item["ts"] = format_rfc3339(item["ts"])
            if item.get("geometry"):
                item["geometry"] = format_geojson(item["geometry"])
            result.append(item)

        return result