from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
import psycopg2
from pydantic import BaseModel, Field, model_validator
from typing import Optional
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from datetime import datetime
from utils.utils import parse_geojson, format_geojson, format_rfc3339


class Trip(BaseModel):
    trip_id : Optional[int] | None = None
    vehicle_id : int
    start_ts : datetime
    end_ts : datetime
    start_geom : Optional[dict] | None = None
    end_geom : Optional[dict] | None = None
    distance_km : Optional[float] | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_timestamp_order(self):
        if self.end_ts <= self.start_ts:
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
        trips : list[Trip] = []
        for row in cursor:
            row = dict(row)
            row["start_geom"] = format_geojson(row["start_geom"])
            row["end_geom"] = format_geojson(row["end_geom"])
            row["start_ts"] = format_rfc3339(row["start_ts"])
            row["end_ts"] = format_rfc3339(row["end_ts"])
            trips.append(Trip(**row))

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
        trips : list[Trip] = []
        for row in cursor:
            row = dict(row)
            row["start_geom"] = format_geojson(row["start_geom"])
            row["end_geom"] = format_geojson(row["end_geom"])
            row["start_ts"] = format_rfc3339(row["start_ts"])
            row["end_ts"] = format_rfc3339(row["end_ts"])
            trips.append(Trip(**row))

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": trips,
            "limit": limit,
            "offset": offset,
            "count": len(trips),
            "start time filter": format_rfc3339(start_time),
            "end time filter": format_rfc3339(end_time)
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
        trips : list[Trip] = []
        for row in cursor:
            row = dict(row)
            row["start_geom"] = format_geojson(row["start_geom"])
            row["end_geom"] = format_geojson(row["end_geom"])
            row["start_ts"] = format_rfc3339(row["start_ts"])
            row["end_ts"] = format_rfc3339(row["end_ts"])
            trips.append(Trip(**row))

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
        trips : list[Trip] = []
        for row in cursor:
            row = dict(row)
            row["start_geom"] = format_geojson(row["start_geom"])
            row["end_geom"] = format_geojson(row["end_geom"])
            row["start_ts"] = format_rfc3339(row["start_ts"])
            row["end_ts"] = format_rfc3339(row["end_ts"])
            trips.append(Trip(**row))

        cursor.close()
        self.pool.putconn(conn)

        result = {
            "items": trips,
            "limit": limit,
            "offset": offset,
            "count": len(trips),
            "start time filter": format_rfc3339(start_time),
            "end time filter": format_rfc3339(end_time),
            "vehicle id filter": vehicle_id
        }

        return result

    def get_trip_by_id(self, trip_id: int):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)
        
        query = """
                select trip_id, vehicle_id, start_ts, end_ts, ST_AsGeoJSON(start_geom) AS start_geom, ST_AsGeoJSON(end_geom) AS end_geom, distance_km 
                from trip where trip_id = %s;
                """
        cursor.execute(query, (trip_id,))
        trip = cursor.fetchone()

        if trip is not None:
            trip["start_geom"] = format_geojson(trip["start_geom"])
            trip["end_geom"] = format_geojson(trip["end_geom"])
            trip["start_ts"] = format_rfc3339(trip["start_ts"])
            trip["end_ts"] = format_rfc3339(trip["end_ts"])        
        
        cursor.close()
        self.pool.putconn(conn)
        
        return dict(trip) if trip is not None else None