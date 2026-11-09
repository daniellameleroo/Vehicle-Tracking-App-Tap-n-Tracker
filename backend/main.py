from datetime import datetime
from typing import Annotated, Optional
from fastapi import FastAPI, Path, Query, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from dao.vehicles import Vehicle, UpdateVehicle
from dao.drivers import Driver
from dao.road_dao import Road, RoadUpdate
from dao.ping_dao import PingCreate, PingUpdate
from dao.trips import Trip, UpdateTrip
from handler.vehicles import VehicleHandler, validate_payload_format
from handler.drivers import DriverHandler
from handler.road_handler import RoadHandler
from handler.ping_handler import PingHandler
from handler.trips import TripHandler


MAX_BIGINT = 2**63 - 1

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
    
# ==========================================
# ROAD SEGMENTS ENDPOINTS
# ==========================================

# GET all road segments
@app.get("/api/v1/road-segments")
async def get_all_roads(
    limit: int = Query(default=20, ge=0),
    offset: int = Query(default=0, ge=0),
    name: str | None = None,
    min_speed_kph: int | None = None,
    max_speed_kph: int | None = None,
    bbox: str | None = None
):
    parsed_bbox = None

    if bbox is not None and bbox.strip():
        try:
            coordinates = bbox.split(",")

            if len(coordinates) != 4:
                raise ValueError()

            parsed_bbox = tuple(
                float(value.strip())
                for value in coordinates
            )

        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="bbox must contain four numeric values"
            )

    return RoadHandler().get_all_roads(
        limit=limit,
        offset=offset,
        name=name,
        min_speed_kph=min_speed_kph,
        max_speed_kph=max_speed_kph,
        bbox=parsed_bbox
    )



# GET road segments as GeoJSON
@app.get("/api/v1/road-segments/geojson")
async def get_roads_geojson(
    limit: int = 15000,
    offset: int = 0,
    name: str | None = None,
    min_speed_kph: int | None = None,
    max_speed_kph: int | None = None
):
    result = RoadHandler().get_roads_geojson(
        limit=limit,
        offset=offset,
        name=name,
        min_speed_kph=min_speed_kph,
        max_speed_kph=max_speed_kph
    )

    return JSONResponse(
        content=result,
        media_type="application/geo+json"
    )


# GET road segment by ID
@app.get("/api/v1/road-segments/{road_id}")
async def get_road_by_id(road_id: int):
    return RoadHandler().get_road_by_id(road_id)


# POST road segment
@app.post("/api/v1/road-segments", status_code=201)
async def create_road(new_road: Road):
    return RoadHandler().create_road(new_road)


# PUT road segment
@app.put("/api/v1/road-segments/{road_id}")
async def update_road(road_id: int, road_data: RoadUpdate):
    return RoadHandler().update_road(road_id, road_data)


# DELETE road segment
@app.delete("/api/v1/road-segments/{road_id}/remove")
async def delete_road(road_id: int):
    return RoadHandler().delete_road(road_id)

# ==========================================
# PING SEGMENTS ENDPOINTS
# ==========================================

@app.get("/api/v1/location-pings")
async def list_location_pings(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    vehicle_id: int | None = Query(default=None, gt=0),
    from_ts: datetime | None = None,
    to_ts: datetime | None = None,
    min_lon: float | None = None,
    min_lat: float | None = None,
    max_lon: float | None = None,
    max_lat: float | None = None,
):
    coords = [min_lon, min_lat, max_lon, max_lat]
    bbox = None
    if any(v is not None for v in coords):
        if any(v is None for v in coords):
            raise HTTPException(status_code=400, detail="All four bbox coordinates are required")
        bbox = coords
    return PingHandler().get_all_pings(
        limit=limit, offset=offset, vehicle_id=vehicle_id,
        from_ts=from_ts, to_ts=to_ts, bbox=bbox,
    )


@app.get("/api/v1/location-pings/{ping_id}")
async def get_location_ping(ping_id: int):
    return PingHandler().get_ping_by_id(ping_id)


@app.post("/api/v1/location-pings", status_code=201)
async def create_location_ping(new_ping: PingCreate):
    return PingHandler().create_ping(new_ping)


@app.put("/api/v1/location-pings/{ping_id}")
async def update_location_ping(ping_id: int, ping_data: PingUpdate):
    return PingHandler().update_ping(ping_id, ping_data)


@app.delete("/api/v1/location-pings/{ping_id}")
async def delete_location_ping(ping_id: int):
    return PingHandler().delete_ping(ping_id)


@app.get("/api/v1/vehicles/{vehicle_id}/pings")
async def get_vehicle_pings(
    vehicle_id: int,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
):
    return PingHandler().get_vehicle_pings(vehicle_id, limit=limit, offset=offset)


# 5.5 Trip

@app.post("/api/v1/trips", status_code=201, response_description="Trip created successfully.")
async def create_trip(new_trip: Trip):
    return TripHandler().create_trip(new_trip)

@app.get("/api/v1/trips", status_code=200, response_description="Trip collection returned.")
async def get_paginated_trips(limit: int, offset: int, vehicle_id: int | None = None, start_time: datetime | None = None, end_time: datetime | None = None):
    if vehicle_id is None and start_time is None and end_time is None:
        return TripHandler().get_paginated_trips(limit, offset)
    elif vehicle_id is None:
        return TripHandler().get_paginated_trips_by_timeframe(limit, offset, start_time, end_time)
    elif start_time is None and end_time is None:
        return TripHandler().get_paginated_trips_by_vehicle(limit, offset, vehicle_id)
    else:
        return TripHandler().get_paginated_trips_by_vehicle_timeframe(limit, offset, vehicle_id, start_time, end_time)

@app.get("/api/v1/trips/{trip_id}", status_code=200, response_description="Trip returned successfully.")
async def get_trip_by_id(trip_id: int):
    return TripHandler().get_trip_by_id(trip_id)

@app.put("/api/v1/trips/{trip_id}", status_code=200, response_description="Trip updated successfully.")
async def update_trip(trip_id: int, trip_data: UpdateTrip):
    return TripHandler().update_trip(trip_id, trip_data)

@app.delete("/api/v1/trips/{trip_id}", status_code=200, response_description="Trip deleted.")
async def delete_trip(trip_id: int):
    return TripHandler().delete_trip(trip_id)

@app.get("/api/v1/vehicles/{vehicle_id}/trips", status_code=200, response_description="Vehicle trips returned.")
async def get_trips_by_vehicle(vehicle_id: int, limit: int, offset: int, start_time: datetime, end_time: datetime):
    return TripHandler().get_trips_by_vehicle(vehicle_id, limit, offset, start_time, end_time)