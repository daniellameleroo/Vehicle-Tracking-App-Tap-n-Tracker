from datetime import timezone
from dao.vehicles import VehicleDAO, Vehicle, UpdateVehicle
from utils.utils import get_current_timestamp, format_rfc3339, format_geojson
from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg2 import errors


async def validate_payload_format(request: Request, exc: RequestValidationError):
    # Spec: GET /road-segments/geojson returns 422 when a query parameter fails type or range validation.
    if request.url.path == "/api/v1/road-segments/geojson":
        return JSONResponse(
            status_code=422,
            content={"detail": "A query parameter fails type or range validation."}
        )
    return JSONResponse(
        status_code=400,
        content={"detail": "Malformed JSON or invalid payload shape."}
    )


class VehicleHandler:
    def format_vehicle(self, vehicle):
        if vehicle is not None and vehicle.get("created_at") is not None and not isinstance(vehicle["created_at"], str):
            vehicle["created_at"] = format_rfc3339(vehicle["created_at"])

        return vehicle

    def format_vehicles(self, result):
        result["items"] = [self.format_vehicle(dict(vehicle)) for vehicle in result["items"]]

        return result

    def create_vehicle(self, new_vehicle : Vehicle):
        dao = VehicleDAO()

        if not dao.vehicle_type_exists(new_vehicle.vehicle_type_id) or not dao.vehicle_status_exists(new_vehicle.vehicle_status_id):
            raise HTTPException(
                status_code = 404,
                detail = "Referenced vehicle_type_id or vehicle_status_id does not exist." 
            )

        if dao.validate_unique_plate_number(new_vehicle.plate_number):
            raise HTTPException(
                status_code = 409,
                detail = "plate_number already exists." 
            )

        new_vehicle.created_at = format_rfc3339(get_current_timestamp())

        vehicle_id = dao.create_vehicle(new_vehicle)
        new_vehicle.vehicle_id = vehicle_id
        return new_vehicle

    def get_paginated_vehicles(self, limit: int, offset: int):
        dao = VehicleDAO()

        if limit < 0 or offset < 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameter values."
            )

        return self.format_vehicles(dao.get_paginated_vehicles(limit, offset))

    def get_paginated_vehicles_by_status(self, limit: int, offset: int, status: str):
        dao = VehicleDAO()

        if limit < 0 or offset < 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameter values."
            )
        
        return self.format_vehicles(dao.get_paginated_vehicles_by_status(limit, offset, status))

    def get_paginated_vehicles_by_plate(self, limit: int, offset: int, plate_number: str):
        dao = VehicleDAO()

        if limit < 0 or offset < 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameter values."
            )
        
        return self.format_vehicles(dao.get_paginated_vehicles_by_plate(limit, offset, plate_number))

    def get_paginated_vehicles_by_status_plate(self, limit: int, offset: int, plate_number: str, vehicle_status: str):
        dao = VehicleDAO()

        if limit < 0 or offset < 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid query parameter values."
            )
        
        return self.format_vehicles(dao.get_paginated_vehicles_by_status_plate(limit, offset, plate_number, vehicle_status))

    def get_vehicle_by_id(self, vehicle_id):
        if vehicle_id < 1:
            raise HTTPException(status_code=400, detail="vehicle_id is not a positive integer.")

        dao = VehicleDAO()
        result = dao.get_vehicle_by_id(vehicle_id)

        if result is None:
            raise HTTPException(status_code=404, detail="vehicle_id does not exist.")
        else:
            return self.format_vehicle(result)

    def update_vehicle(self, vehicle_id: int, vehicle_data: UpdateVehicle):
        dao = VehicleDAO()
        temp = dao.get_vehicle_by_id(vehicle_id)

        if not vehicle_data.model_fields_set:
            raise HTTPException(
                status_code=400,
                detail="Malformed JSON or empty patch request."
            )
        elif temp is None:
            raise HTTPException(
                status_code=404,
                detail="vehicle_id or referenced foreign key does not exist."
            )
        elif vehicle_data.vehicle_type_id is not None and not dao.vehicle_type_exists(vehicle_data.vehicle_type_id):
            raise HTTPException(
                status_code=404,
                detail="vehicle_id or referenced foreign key does not exist."
            )
        elif vehicle_data.vehicle_status_id is not None and not dao.vehicle_status_exists(vehicle_data.vehicle_status_id):
            raise HTTPException(
                status_code=404,
                detail="vehicle_id or referenced foreign key does not exist."
            )
        elif dao.validate_unique_plate_number(vehicle_data.plate_number):
            raise HTTPException(
                status_code = 409,
                detail = "Updated plate_number conflicts with another vehicle." 
            )
        else:
            result = dao.update_vehicle(vehicle_id, vehicle_data)
            if result is None:
                raise HTTPException(
                    status_code=400,
                    detail="Malformed JSON or empty patch request."
                )

            return self.format_vehicle(result)

    def delete_vehicle(self, vehicle_id: int):
        dao = VehicleDAO()

        try:
            result = dao.delete_vehicle(vehicle_id)
        except errors.ForeignKeyViolation:
            raise HTTPException(
                status_code=409,
                detail="Vehicle is referenced by assignments, pings or trips."
            )

        if not result:
            raise HTTPException(
                status_code=404,
                detail="vehicle_id does not exist."
            )
        else:
            return {"message": "Vehicle deleted successfully.", "vehicle_id": vehicle_id}

    def get_vehicle_current_location(self, vehicle_id: int):
        dao = VehicleDAO()
        result = dao.get_vehicle_current_location(vehicle_id)

        if vehicle_id < 1:
            raise HTTPException(
                status_code=400,
                detail="vehicle_id is not a positive integer."
            )
        elif dao.get_vehicle_by_id(vehicle_id) is None:
            raise HTTPException(
                status_code=404,
                detail="vehicle_id does not exist."
            )
        elif result is None:
            raise HTTPException(
                status_code=204,
                detail="Vehicle exists but has no recorded pings yet."
            )
        else:
            result["last_geom"] = format_geojson(result["last_geom"])
            result["last_ts"] = format_rfc3339(result["last_ts"])
            return result

    def get_vehicle_breadcrumbs(self, vehicle_id, start_ts, end_ts):
        dao = VehicleDAO()
        temp = dao.get_vehicle_by_id(vehicle_id)

        if temp is None:
            raise HTTPException(
                status_code=404,
                detail="vehicle_id does not exist."
            )
        elif start_ts.tzinfo is None or end_ts.tzinfo is None:
            raise HTTPException(
                status_code=400,
                detail="start_ts and end_ts must include a timezone."
            )
        elif start_ts >= end_ts:
            raise HTTPException(
                status_code=400,
                detail="end_ts must be greater than start_ts."
            )

        start_ts = start_ts.astimezone(timezone.utc).replace(tzinfo=None)
        end_ts = end_ts.astimezone(timezone.utc).replace(tzinfo=None)
        result = dao.get_vehicle_breadcrumbs(vehicle_id, start_ts, end_ts)
        return result