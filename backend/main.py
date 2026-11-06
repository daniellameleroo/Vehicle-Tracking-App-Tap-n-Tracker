from typing import Annotated, Optional
from fastapi import FastAPI, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from dao.vehicles import Vehicle
from dao.drivers import Driver
from handler.vehicles import VehicleHandler, validate_payload_format
from handler.road_handler import router as road_router
from handler.drivers import DriverHandler


MAX_BIGINT = 2**63 - 1

app = FastAPI()
app.include_router(road_router)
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


@app.post("/api/v1/vehicles", status_code=201, response_description="Vehicle was created successfully.")
async def create_vehicle(new_vehicle: Vehicle):
    return VehicleHandler().create_vehicle(new_vehicle)


@app.get("/api/v1/drivers")
async def get_drivers(
    name: Optional[str] = None,
    license_number: Optional[str] = None,
    limit: Annotated[int, Query(ge=0, le=MAX_BIGINT)] = 20,
    offset: Annotated[int, Query(ge=0, le=MAX_BIGINT)] = 0,
):
    return DriverHandler().get_drivers(name, license_number, limit, offset)


@app.get("/api/v1/drivers/{driver_id}")
async def get_driver(driver_id: Annotated[int, Path(gt=0)]):
    return DriverHandler().get_driver(driver_id)


@app.post("/api/v1/drivers", status_code=201, response_description="Driver was created successfully.")
async def create_driver(new_driver: Driver):
    return DriverHandler().create_driver(new_driver)


@app.put("/api/v1/drivers/{driver_id}")
async def update_driver(driver_id: Annotated[int, Path(gt=0)], driver: Driver):
    return DriverHandler().update_driver(driver_id, driver)


@app.delete("/api/v1/drivers/{driver_id}")
async def delete_driver(driver_id: Annotated[int, Path(gt=0)]):
    return DriverHandler().delete_driver(driver_id)
