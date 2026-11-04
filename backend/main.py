from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from dao.vehicles import Vehicle
from handler.vehicles import VehicleHandler, validate_payload_format
from handler.road_handler import router as road_router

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
