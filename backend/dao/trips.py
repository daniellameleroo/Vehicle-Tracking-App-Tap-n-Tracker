from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
import psycopg2
from pydantic import BaseModel, Field, model_validator
from typing import Optional
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool
from datetime import datetime
from utils.utils import parse_geojson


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