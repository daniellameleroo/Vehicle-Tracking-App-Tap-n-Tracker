from dao.trips import TripDAO, Trip, UpdateTrip
from dao.vehicles import VehicleDAO
from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from utils.utils import format_rfc3339, format_geojson
from utils.geometry import GeometryUtils
from datetime import datetime, timezone


async def validate_payload_format(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"detail": "Malformed JSON or invalid payload shape."}
    )


class TripHandler:
    def format_trip_response(self, trip):
        if trip is None:
            return None

        if trip["start_geom"] is not None:
            trip["start_geom"] = format_geojson(trip["start_geom"])
        if trip["end_geom"] is not None:
            trip["end_geom"] = format_geojson(trip["end_geom"])

        trip["start_ts"] = format_rfc3339(trip["start_ts"])
        trip["end_ts"] = format_rfc3339(trip["end_ts"])

        return trip

    def format_trip_response_paginated(self, result):
        result["items"] = [
            self.format_trip_response(trip)
            for trip in result["items"]
        ]

        return result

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

            try:
                if new_trip.start_geom is not None:
                    new_trip.start_geom = GeometryUtils.validate_point(new_trip.start_geom)

                if new_trip.end_geom is not None:
                    new_trip.end_geom = GeometryUtils.validate_point(new_trip.end_geom)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Malformed geometry or invalid JSON."
                )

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

    def get_paginated_trips(self, limit: int, offset: int, vehicle_id: int = None, from_ts: datetime = None, to_ts: datetime = None):
        dao = TripDAO()

        for value in (from_ts, to_ts):
            if value is not None and value.tzinfo is None:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid query parameter values."
                )

        if from_ts is not None and to_ts is not None and from_ts > to_ts:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameter values."
            )

        from_ts = from_ts.astimezone(timezone.utc).replace(tzinfo=None) if from_ts is not None else None
        to_ts = to_ts.astimezone(timezone.utc).replace(tzinfo=None) if to_ts is not None else None

        trips, count = dao.get_trips(limit, offset, vehicle_id, from_ts, to_ts)

        for trip in trips:
            trip["start_ts"] = format_rfc3339(trip["start_ts"])
            trip["end_ts"] = format_rfc3339(trip["end_ts"])

        return {
            "items": trips,
            "limit": limit,
            "offset": offset,
            "count": count
        }
    
    def get_paginated_trips_by_timeframe(self, limit: int, offset: int, start_time: datetime, end_time: datetime):
        dao = TripDAO()

        if limit < 0 or offset < 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameter values."
            )
        
        result = dao.get_paginated_trips_by_timeframe(limit, offset, start_time, end_time)

        if result["start time filter"] is not None:
            result["start time filter"] = format_rfc3339(start_time)
        
        if result["end time filter"] is not None:
            result["end time filter"] = format_rfc3339(end_time)

        return self.format_trip_response_paginated(result)
    
    def get_paginated_trips_by_vehicle(self, limit: int, offset: int, vehicle_id: int):
        dao = TripDAO()

        if limit < 0 or offset < 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameter values."
            )
        
        result = dao.get_paginated_trips_by_vehicle(limit, offset, vehicle_id)

        return self.format_trip_response_paginated(result)
    
    def get_paginated_trips_by_vehicle_timeframe(self, limit: int, offset: int, vehicle_id: int, start_time: datetime, end_time: datetime):
        dao = TripDAO()

        if limit < 0 or offset < 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameter values."
            )
        
        result = dao.get_paginated_trips_by_vehicle_timeframe(limit, offset, vehicle_id, start_time, end_time)

        if result["start time filter"] is not None:
            result["start time filter"] = format_rfc3339(start_time)
        
        if result["end time filter"] is not None:
            result["end time filter"] = format_rfc3339(end_time)

        return self.format_trip_response_paginated(result)

    def get_trip_by_id(self, trip_id: int):
        dao = TripDAO()
        result = dao.get_trip_by_id(trip_id)

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="trip_id does not exist."
            )
        else:
            return self.format_trip_response(result)

    def update_trip(self, trip_id: int, trip_data: UpdateTrip):
        dao = TripDAO()
        current_trip_data = dao.get_trip_by_id(trip_id)

        if current_trip_data is None:
            raise HTTPException(
                status_code=404,
                detail="trip_id or referenced vehicle_id does not exist."
            )

        final_start_ts = (
            trip_data.start_ts.astimezone(timezone.utc).replace(tzinfo=None)
            if trip_data.start_ts is not None
            else current_trip_data["start_ts"]
        )
        final_end_ts = (
            trip_data.end_ts.astimezone(timezone.utc).replace(tzinfo=None)
            if trip_data.end_ts is not None
            else current_trip_data["end_ts"]
        )

        if not trip_data.model_fields_set:
            raise HTTPException(
                status_code=400,
                detail="Malformed JSON or empty patch request."
            )
        elif current_trip_data is None:
            raise HTTPException(
                status_code=404,
                detail="trip_id or referenced vehicle_id does not exist."
            )
        elif trip_data.vehicle_id is not None and VehicleDAO().get_vehicle_by_id(trip_data.vehicle_id) is None:
            raise HTTPException(
                status_code=404,
                detail="trip_id or referenced vehicle does not exist."
            )
        elif final_end_ts <= final_start_ts:
            raise HTTPException(
                status_code=422,
                detail="Validation failed."
            )
        else:
            if trip_data.start_ts is not None:
                trip_data.start_ts = trip_data.start_ts.astimezone(timezone.utc).replace(tzinfo=None)
            
            if trip_data.end_ts is not None:
                trip_data.end_ts = trip_data.end_ts.astimezone(timezone.utc).replace(tzinfo=None)

            try:
                if trip_data.start_geom is not None:
                    trip_data.start_geom = GeometryUtils.validate_point(trip_data.start_geom)

                if trip_data.end_geom is not None:
                    trip_data.end_geom = GeometryUtils.validate_point(trip_data.end_geom)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Malformed geometry or invalid JSON."
                )

            result = dao.update_trip(trip_id, trip_data)

            if result is None:
                raise HTTPException(
                    status_code=400,
                    detail="Malformed JSON or empty patch request."
                )

            if result["start_ts"] is not None:
                result["start_ts"] = format_rfc3339(result["start_ts"])

            if result["end_ts"] is not None:
                result["end_ts"] = format_rfc3339(result["end_ts"])

            if result["start_geom"] is not None:
                result["start_geom"] = format_geojson(result["start_geom"])

            if result["end_geom"] is not None:
                result["end_geom"] = format_geojson(result["end_geom"])
            
            return result

    def delete_trip(self, trip_id: int):
        dao = TripDAO()
        result = dao.delete_trip(trip_id)

        if not result:
            raise HTTPException(
                status_code=404,
                detail="trip_id does not exist."
            )
        else:
            return {"message": "Trip deleted successfully.", "trip_id": trip_id}

    def get_trips_by_vehicle(self, vehicle_id: int, limit: int, offset: int, from_ts: datetime, to_ts: datetime):
        dao = TripDAO()

        if vehicle_id < 1:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameters."
            )

        for value in (from_ts, to_ts):
            if value is not None and value.tzinfo is None:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid query parameters."
                )

        if from_ts is not None and to_ts is not None and from_ts > to_ts:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameters."
            )

        if VehicleDAO().get_vehicle_by_id(vehicle_id) is None:
            raise HTTPException(
                status_code=404,
                detail="vehicle_id does not exist."
            )

        from_ts = from_ts.astimezone(timezone.utc).replace(tzinfo=None) if from_ts is not None else None
        to_ts = to_ts.astimezone(timezone.utc).replace(tzinfo=None) if to_ts is not None else None

        trips, count = dao.get_vehicle_trips(vehicle_id, limit, offset, from_ts, to_ts)

        for trip in trips:
            trip["start_ts"] = format_rfc3339(trip["start_ts"])
            trip["end_ts"] = format_rfc3339(trip["end_ts"])

        return {
            "vehicle_id": vehicle_id,
            "items": trips,
            "limit": limit,
            "offset": offset,
            "count": count
        }
