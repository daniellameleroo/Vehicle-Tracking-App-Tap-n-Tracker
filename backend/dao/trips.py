from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
import psycopg2
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from datetime import datetime
from utils.utils import parse_geojson


class Trip(BaseModel):
    trip_id : Optional[int] | None = None
    vehicle_id : int = Field(gt=0, le=2**63 - 1)
    start_ts : datetime
    end_ts : datetime
    start_geom : Optional[dict] | None = None
    end_geom : Optional[dict] | None = None
    distance_km : Optional[float] | None = Field(default=None, ge=0)

    @field_validator("start_ts", "end_ts")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Timestamp must include a timezone")

        return value

    @model_validator(mode="after")
    def validate_timestamp_order(self):
        if self.end_ts <= self.start_ts:
            raise ValueError("end_ts must be later than start_ts")

        return self


class UpdateTrip(BaseModel):
    trip_id : Optional[int] | None = None
    vehicle_id : Optional[int] | None = None
    start_ts : Optional[datetime] | None = None
    end_ts : Optional[datetime] | None = None
    start_geom : Optional[dict] | None = None
    end_geom : Optional[dict] | None = None
    distance_km : Optional[float] | None = Field(default=None, ge=0)

    @field_validator("start_ts", "end_ts")
    @classmethod
    def require_timezone(cls, value):
        if value is not None and value.tzinfo is None:
            raise ValueError("Timestamp must include a timezone")

        return value

    @model_validator(mode="after")
    def validate_timestamp_order(self):
        if self.start_ts and self.end_ts and self.end_ts <= self.start_ts:
            raise ValueError("end_ts must be later than start_ts")

        return self


class TripDAO:
    def __init__(self):
        self.pool = SimpleConnectionPool(POOL_CONFIG["minconn"],
                                         POOL_CONFIG["maxconn"],
                                         **PG_DB_CONFIG)

    def create_trip(self, new_trip: Trip) -> Trip:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        trip_data = new_trip.model_dump(exclude_none=True)

        fields = "vehicle_id, start_ts, end_ts"
        values = "%(vehicle_id)s, %(start_ts)s, %(end_ts)s"

        if new_trip.start_geom is not None:
            fields += ", start_geom"
            values += ", ST_SetSRID(ST_GeomFromGeoJSON(%(start_geom)s), 4326)"
            trip_data["start_geom"] = parse_geojson(new_trip.start_geom, "Point")
        if new_trip.end_geom is not None:
            fields += ", end_geom"
            values += ", ST_SetSRID(ST_GeomFromGeoJSON(%(end_geom)s), 4326)"
            trip_data["end_geom"] = parse_geojson(new_trip.end_geom, "Point")
        if new_trip.distance_km is not None:
            fields += ", distance_km"
            values += ", %(distance_km)s"
        
        query = f"""
                insert into
                trip ({fields})
                values ({values})
                returning trip_id, vehicle_id, start_ts, end_ts, ST_AsGeoJSON(start_geom) AS start_geom, ST_AsGeoJSON(end_geom) AS end_geom, distance_km;
                """
        cursor.execute(query, trip_data)
        trip = cursor.fetchone()
        
        conn.commit()
        cursor.close()
        self.pool.putconn(conn)

        return dict(trip) if trip is not None else None

    def get_paginated_trips(self, limit: int, offset: int):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)
        
        query = """
                select trip_id, vehicle_id, start_ts, end_ts, ST_AsGeoJSON(start_geom) AS start_geom, ST_AsGeoJSON(end_geom) AS end_geom, distance_km
                from trip 
                limit %(limit)s offset %(offset)s;
                """
        cursor.execute(query, {"limit": limit, "offset": offset})
        trips = [dict(row) for row in cursor]

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": trips,
            "limit": limit,
            "offset": offset,
            "count": len(trips)
        }

        return result

    def get_paginated_trips_by_timeframe(self, limit: int, offset: int, start_time: datetime, end_time: datetime):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        timeframe = []
        if start_time is not None:
            timeframe.append("start_ts >= %(start_time)s")
        if end_time is not None:
            timeframe.append("end_ts <= %(end_time)s")
        timeframe_str = " and ".join(timeframe)
        
        query = f"""
                select trip_id, vehicle_id, start_ts, end_ts, ST_AsGeoJSON(start_geom) AS start_geom, ST_AsGeoJSON(end_geom) AS end_geom, distance_km
                from trip 
                where {timeframe_str}
                limit %(limit)s offset %(offset)s;
                """
        cursor.execute(query, {"limit": limit, "offset": offset, "start_time": start_time, "end_time": end_time})
        trips = [dict(row) for row in cursor]

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": trips,
            "limit": limit,
            "offset": offset,
            "count": len(trips),
            "start time filter": start_time,
            "end time filter": end_time
        }

        return result

    def get_paginated_trips_by_vehicle(self, limit: int, offset: int, vehicle_id: int):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)
        
        query = """
                select trip_id, vehicle_id, start_ts, end_ts, ST_AsGeoJSON(start_geom) AS start_geom, ST_AsGeoJSON(end_geom) AS end_geom, distance_km
                from trip 
                where vehicle_id = %(vehicle_id)s
                limit %(limit)s offset %(offset)s;
                """
        cursor.execute(query, {"limit": limit, "offset": offset, "vehicle_id": vehicle_id})
        trips = [dict(row) for row in cursor]

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": trips,
            "limit": limit,
            "offset": offset,
            "count": len(trips),
            "vehicle id filter": vehicle_id
        }

        return result

    def get_paginated_trips_by_vehicle_timeframe(self, limit: int, offset: int, vehicle_id: int, start_time: datetime, end_time: datetime):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        timeframe = []
        if start_time is not None:
            timeframe.append("start_ts >= %(start_time)s")
        if end_time is not None:
            timeframe.append("end_ts <= %(end_time)s")
        timeframe_str = " and ".join(timeframe)
        
        query = f"""
                select trip_id, vehicle_id, start_ts, end_ts, ST_AsGeoJSON(start_geom) AS start_geom, ST_AsGeoJSON(end_geom) AS end_geom, distance_km
                from trip 
                where {timeframe_str}
                and vehicle_id = %(vehicle_id)s
                limit %(limit)s offset %(offset)s;"""
        cursor.execute(query, {"limit": limit, "offset": offset, "start_time": start_time, "end_time": end_time, "vehicle_id": vehicle_id})
        trips = [dict(row) for row in cursor]

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": trips,
            "limit": limit,
            "offset": offset,
            "count": len(trips),
            "start time filter": start_time,
            "end time filter": end_time,
            "vehicle id filter": vehicle_id
        }

        return result

    def get_trips(self, limit: int, offset: int, vehicle_id: int = None, from_ts: datetime = None, to_ts: datetime = None):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        conditions = []
        if vehicle_id is not None:
            conditions.append("vehicle_id = %(vehicle_id)s")
        if from_ts is not None:
            conditions.append("start_ts >= %(from_ts)s")
        if to_ts is not None:
            conditions.append("end_ts <= %(to_ts)s")
        where = " where " + " and ".join(conditions) if conditions else ""

        params = {"limit": limit, "offset": offset, "vehicle_id": vehicle_id, "from_ts": from_ts, "to_ts": to_ts}

        cursor.execute("select count(*) from trip" + where, params)
        count = cursor.fetchone()[0]

        query = f"""
                select trip_id, vehicle_id, start_ts, end_ts, distance_km
                from trip{where}
                order by trip_id
                limit %(limit)s offset %(offset)s;
                """
        cursor.execute(query, params)
        trips = [dict(row) for row in cursor]

        cursor.close()
        self.pool.putconn(conn)

        return trips, count

    def get_vehicle_trips(self, vehicle_id: int, limit: int, offset: int, from_ts: datetime = None, to_ts: datetime = None):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        where = "where vehicle_id = %(vehicle_id)s"
        if from_ts is not None:
            where += " and start_ts >= %(from_ts)s"
        if to_ts is not None:
            where += " and end_ts <= %(to_ts)s"

        params = {"vehicle_id": vehicle_id, "limit": limit, "offset": offset, "from_ts": from_ts, "to_ts": to_ts}

        cursor.execute(f"select count(*) from trip {where};", params)
        count = cursor.fetchone()[0]

        query = f"""
                select trip_id, start_ts, end_ts, distance_km
                from trip {where}
                order by trip_id
                limit %(limit)s offset %(offset)s;
                """
        cursor.execute(query, params)
        trips = [dict(row) for row in cursor]

        cursor.close()
        self.pool.putconn(conn)

        return trips, count

    def get_trip_by_id(self, trip_id: int):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)
        
        query = """
                select trip_id, vehicle_id, start_ts, end_ts, ST_AsGeoJSON(start_geom) AS start_geom, ST_AsGeoJSON(end_geom) AS end_geom, distance_km 
                from trip where trip_id = %s;
                """
        cursor.execute(query, (trip_id,))
        trip = cursor.fetchone()        
        
        cursor.close()
        self.pool.putconn(conn)
        
        return dict(trip) if trip is not None else None

    def update_trip(self, trip_id: int, trip_data: UpdateTrip) -> UpdateTrip:
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        update_fields: list[str] = []
        update_values = {}
        if trip_data.vehicle_id is not None:
            update_fields.append("vehicle_id = %(vehicle_id)s")
            update_values["vehicle_id"] = trip_data.vehicle_id
        if trip_data.start_ts is not None:
            update_fields.append("start_ts = %(start_ts)s")
            update_values["start_ts"] = trip_data.start_ts
        if trip_data.end_ts is not None:
            update_fields.append("end_ts = %(end_ts)s")
            update_values["end_ts"] = trip_data.end_ts
        if trip_data.start_geom is not None:
            update_fields.append("start_geom = ST_SetSRID(ST_GeomFromGeoJSON(%(start_geom)s), 4326)")
            update_values["start_geom"] = parse_geojson(trip_data.start_geom, "Point") 
        if trip_data.end_geom is not None:
            update_fields.append("end_geom = ST_SetSRID(ST_GeomFromGeoJSON(%(end_geom)s), 4326)")
            update_values["end_geom"] = parse_geojson(trip_data.end_geom, "Point") 
        if trip_data.distance_km is not None:
            update_fields.append("distance_km = %(distance_km)s")
            update_values["distance_km"] = trip_data.distance_km

        update_fields_str = ", ".join(update_fields)

        if not update_fields:
            cursor.close()
            self.pool.putconn(conn)
            return None

        update_values["trip_id"] = trip_id

        query = f"""
                update trip
                set {update_fields_str}
                where trip_id = %(trip_id)s
                returning trip_id, vehicle_id, start_ts, end_ts, ST_AsGeoJSON(start_geom) AS start_geom, ST_AsGeoJSON(end_geom) AS end_geom, distance_km;
                """
        cursor.execute(query, update_values)
        updated_trip = cursor.fetchone()
        conn.commit()

        cursor.close()
        self.pool.putconn(conn)

        return dict(updated_trip) if updated_trip is not None else None

    def delete_trip(self, trip_id: int):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                delete from trip where trip_id = %s;
                """
        cursor.execute(query, (trip_id,))
        rows = cursor.rowcount
        conn.commit()

        cursor.close()
        self.pool.putconn(conn)

        return rows == 1