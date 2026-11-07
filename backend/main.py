from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from dao.vehicles import Vehicle, UpdateVehicle
from handler.vehicles import VehicleHandler, validate_payload_format

app = FastAPI()
origins = ['*'] # CHANGE TO REAL ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(
    RequestValidationError,
    validate_payload_format
)


# 5.1 Vehicle

@app.post("/api/v1/vehicles", status_code=201, response_description="Vehicle was created successfully.")
async def create_vehicle(new_vehicle: Vehicle):
    return VehicleHandler().create_vehicle(new_vehicle)

@app.get("/api/v1/vehicles", status_code=200, response_description="Vehicle collection returned successfully.")
async def get_paginated_vehicles(limit: int, offset: int, plate_number: str | None = None, vehicle_status: str | None = None):
    if plate_number is None and vehicle_status is None:
        return VehicleHandler().get_paginated_vehicles(limit, offset)
    elif plate_number is None:
        return VehicleHandler().get_paginated_vehicles_by_status(limit, offset, vehicle_status)
    elif vehicle_status is None:
        return VehicleHandler().get_paginated_vehicles_by_plate(limit, offset, plate_number)
    else:
        return VehicleHandler().get_paginated_vehicles_by_status_plate(limit, offset, plate_number, vehicle_status)

@app.get("/api/v1/vehicles/{vehicle_id}", status_code=200, response_description="Vehicle returned successfully.")
async def get_vehicle_by_id(vehicle_id: int):
    return VehicleHandler().get_vehicle_by_id(vehicle_id)

@app.put("/api/v1/vehicles/{vehicle_id}", status_code=200, response_description="Vehicle updated successfully.")
async def update_vehicle(vehicle_id: int, vehicle_data: UpdateVehicle):
    return VehicleHandler().update_vehicle(vehicle_id, vehicle_data)

@app.delete("/api/v1/vehicles/{vehicle_id}", status_code=200, response_description="Vehicle deleted successfully.")
async def delete_vehicle(vehicle_id: int):
    return VehicleHandler().delete_vehicle(vehicle_id)

@app.get("/api/v1/vehicles/{vehicle_id}/current_location", status_code=200, response_description="Current location returned.")
async def get_vehicle_current_location(vehicle_id: int):
    return VehicleHandler().get_vehicle_current_location(vehicle_id)