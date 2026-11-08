from dao.trips import TripDAO, Trip
from dao.vehicles import VehicleDAO
from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from utils.utils import get_current_timestamp, format_rfc3339, parse_rfc3339, format_geojson
from utils.geometry import GeometryUtils
from datetime import datetime, timezone


async def validate_payload_format(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"detail": "Malformed JSON or invalid payload shape."}
    )


class TripHandler:
    def create_trip(self, new_trip: Trip):
        dao = TripDAO()

        if VehicleDAO().get_vehicle_by_id(new_trip.vehicle_id) is None:
            raise HTTPException(
                status_code=404,
                detail="vehicle_id does not exist."
            )
        else:
            new_trip.start_ts = new_trip.start_ts.astimezone(timezone.utc).replace(tzinfo=None)
            new_trip.end_ts = new_trip.end_ts.astimezone(timezone.utc).replace(tzinfo=None)

            if new_trip.start_geom is not None:
                new_trip.start_geom = GeometryUtils.validate_point(new_trip.start_geom)

            if new_trip.end_geom is not None:
                new_trip.end_geom = GeometryUtils.validate_point(new_trip.end_geom)

            result = dao.create_trip(new_trip)

            if result["start_ts"] is not None:
                result["start_ts"] = format_rfc3339(result["start_ts"])

            if result["end_ts"] is not None:
                result["end_ts"] = format_rfc3339(result["end_ts"])

            if result["start_geom"] is not None:
                result["start_geom"] = format_geojson(result["start_geom"])

            if result["end_geom"] is not None:
                result["end_geom"] = format_geojson(result["end_geom"])
            
            return result

    def get_paginated_trips(self, limit: int, offset: int):
        dao = TripDAO()
        return dao.get_paginated_trips(limit, offset)
    
    def get_paginated_trips_by_timeframe(self, limit: int, offset: int, start_time: datetime, end_time: datetime):
        dao = TripDAO()
        return dao.get_paginated_trips_by_timeframe(limit, offset, start_time, end_time)
    
    def get_paginated_trips_by_vehicle(self, limit: int, offset: int, vehicle_id: int):
        dao = TripDAO()
        return dao.get_paginated_trips_by_vehicle(limit, offset, vehicle_id)
    
    def get_paginated_trips_by_vehicle_timeframe(self, limit: int, offset: int, vehicle_id: int, start_time: datetime, end_time: datetime):
        dao = TripDAO()
        return dao.get_paginated_trips_by_vehicle_timeframe(limit, offset, vehicle_id, start_time, end_time)

    def get_trip_by_id(self, trip_id: int):
        dao = TripDAO()
        result = dao.get_trip_by_id(trip_id)

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="trip_id does not exist."
            )
        else:
            return result