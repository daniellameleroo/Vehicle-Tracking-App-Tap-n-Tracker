"""Road Segment handlers.

Compatible with the RoadDAO using database-generated road_id values.
The database identity migration is applied to PostgreSQL separately.
"""

from fastapi import APIRouter, HTTPException, Query, Body, Request
from fastapi.responses import JSONResponse
from dao.road_dao import RoadDAO
from config.dbconfig import PG_DB_CONFIG
import math

router = APIRouter(prefix="/api/v1")


# ==========================================
# GET /api/v1/road-segments/geojson
# ==========================================
@router.get(
    "/road-segments/geojson",
    response_class=JSONResponse
)
def get_road_segments_geojson(
    request: Request,
    limit: str = Query(default="15000"),
    offset: str = Query(default="0"),
    name: str | None = None,
    min_speed_kph: str | None = None,
    max_speed_kph: str | None = None
):
    # GeoJSON endpoint does not support bbox
    if "bbox" in request.query_params:
        raise HTTPException(
            status_code=400,
            detail="bbox is not supported on this endpoint"
        )

    # Validate pagination
    try:
        limit_value = int(limit)
        offset_value = int(offset)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="limit and offset must be integers"
        )

    if limit_value < 0 or offset_value < 0:
        raise HTTPException(
            status_code=422,
            detail="limit and offset must be non-negative"
        )

    # Validate speed filters
    try:
        min_speed = (
            float(min_speed_kph)
            if min_speed_kph is not None else None
        )
        max_speed = (
            float(max_speed_kph)
            if max_speed_kph is not None else None
        )
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Speed filters must be numeric"
        )

    for speed in (min_speed, max_speed):
        if speed is not None and (
            not math.isfinite(speed) or speed < 0
        ):
            raise HTTPException(
                status_code=422,
                detail="Speed filters must be finite and non-negative"
            )

    if (
        min_speed is not None
        and max_speed is not None
        and min_speed > max_speed
    ):
        raise HTTPException(
            status_code=400,
            detail="Minimum speed cannot exceed maximum speed"
        )

    dao = RoadDAO(PG_DB_CONFIG["dsn"])

    result = dao.get_roads_geojson(
        limit=limit_value,
        offset=offset_value,
        name=name,
        min_speed_kph=min_speed,
        max_speed_kph=max_speed
    )

    return JSONResponse(
        content=result,
        media_type="application/geo+json"
    )


# ==========================================
# GET /api/v1/road-segments
# List roads with filtering and pagination
# ==========================================
@router.get("/road-segments")
def get_all_road_segments(
    limit: str = Query(default="20"),
    offset: str = Query(default="0"),
    name: str | None = None,
    min_speed_kph: str | None = None,
    max_speed_kph: str | None = None,
    bbox: str | None = None
):
    # Validate pagination
    try:
        limit_value = int(limit)
        offset_value = int(offset)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="limit and offset must be integers"
        )

    if limit_value < 0 or offset_value < 0:
        raise HTTPException(
            status_code=400,
            detail="limit and offset must be non-negative"
        )

    # Validate speed filters
    try:
        min_speed = (
            float(min_speed_kph)
            if min_speed_kph is not None else None
        )
        max_speed = (
            float(max_speed_kph)
            if max_speed_kph is not None else None
        )
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Speed filters must be numeric"
        )

    for value in (min_speed, max_speed):
        if value is not None and (
            not math.isfinite(value) or value < 0
        ):
            raise HTTPException(
                status_code=400,
                detail="Speed filters must be finite and non-negative"
            )

    if (
        min_speed is not None
        and max_speed is not None
        and min_speed > max_speed
    ):
        raise HTTPException(
            status_code=400,
            detail="Minimum speed cannot exceed maximum speed"
        )

    # Validate geographic bounding box
    bbox_values = None

    if bbox is not None:
        try:
            bbox_values = [
                float(value.strip())
                for value in bbox.split(",")
            ]
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid bbox values"
            )

        if len(bbox_values) != 4:
            raise HTTPException(
                status_code=400,
                detail="bbox requires four coordinates"
            )

        min_lon, min_lat, max_lon, max_lat = bbox_values

        if not all(math.isfinite(x) for x in bbox_values):
            raise HTTPException(
                status_code=400,
                detail="bbox must contain finite numbers"
            )

        if not (
            -180 <= min_lon < max_lon <= 180
            and -90 <= min_lat < max_lat <= 90
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid bbox coordinate range"
            )

    dao = RoadDAO(PG_DB_CONFIG["dsn"])

    return dao.get_all_roads(
        limit=limit_value,
        offset=offset_value,
        name=name,
        min_speed_kph=min_speed,
        max_speed_kph=max_speed,
        bbox=bbox_values
    )


# ==========================================
# GET /api/v1/road-segments/{road_id}
# Get a single road by ID
# ==========================================
@router.get("/road-segments/{road_id}")
def get_road_segment(road_id: int):

    if road_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="road_id must be a positive integer"
        )

    dao = RoadDAO(PG_DB_CONFIG["dsn"])
    road = dao.get_road_by_id(road_id)

    if road is None:
        raise HTTPException(
            status_code=404,
            detail="Road segment not found"
        )

    return road


# ==========================================
# POST /api/v1/road-segments
# Create a new road segment
# ==========================================
@router.post("/road-segments", status_code=201)
def create_road_segment(data: dict = Body(...)):

    # Validate road name
    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        raise HTTPException(
            status_code=400,
            detail="name is required and cannot be empty"
        )

    data["name"] = name.strip()

    # Validate speed limit
    speed = data.get("speed_limit_kph")

    if speed is not None:
        if (
            isinstance(speed, bool)
            or not isinstance(speed, int)
            or not (0 <= speed <= 9223372036854775807)
        ):
            raise HTTPException(
                status_code=400,
                detail="speed_limit_kph must be a non-negative integer"
            )

    # Validate direction
    direction = data.get("direction", "both")

    if direction not in ("both", "forward"):
        raise HTTPException(
            status_code=400,
            detail="direction must be 'both' or 'forward'"
        )

    # Validate is_oneway
    is_oneway = data.get("is_oneway", False)

    if not isinstance(is_oneway, bool):
        raise HTTPException(
            status_code=400,
            detail="is_oneway must be a boolean"
        )

    # Validate GeoJSON LineString
    geom = data.get("geom")

    if not isinstance(geom, dict):
        raise HTTPException(
            status_code=400,
            detail="geom is required"
        )

    if geom.get("type") != "LineString":
        raise HTTPException(
            status_code=400,
            detail="geom must be a LineString"
        )

    coordinates = geom.get("coordinates")

    if not isinstance(coordinates, list) or len(coordinates) < 2:
        raise HTTPException(
            status_code=400,
            detail="LineString requires at least two coordinates"
        )

    points = []

    for point in coordinates:
        if not isinstance(point, list) or len(point) != 2:
            raise HTTPException(
                status_code=400,
                detail="Each coordinate must be [longitude, latitude]"
            )

        lon, lat = point

        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in (lon, lat)
        ):
            raise HTTPException(
                status_code=400,
                detail="Coordinates must be finite numbers"
            )

        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise HTTPException(
                status_code=400,
                detail="Coordinates are outside WGS84 ranges"
            )

        points.append((lon, lat))

    if len(set(points)) < 2:
        raise HTTPException(
            status_code=400,
            detail="LineString must contain distinct points"
        )

    # Insert road through DAO
    dao = RoadDAO(PG_DB_CONFIG["dsn"])

    return dao.create_road(data)


# ==========================================
# PUT /api/v1/road-segments/{road_id}
# ==========================================
@router.put("/road-segments/{road_id}")
def update_road_segment(
    road_id: int,
    data: dict = Body(...)
):
    if road_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="road_id must be a positive integer"
        )

    if not data:
        raise HTTPException(
            status_code=400,
            detail="Update payload cannot be empty"
        )

    allowed_fields = {
        "name",
        "speed_limit_kph",
        "is_oneway",
        "direction",
        "geom"
    }

    if not set(data).issubset(allowed_fields):
        raise HTTPException(
            status_code=400,
            detail="Unknown or non-updatable fields"
        )

    # Validate name
    if "name" in data:
        name = data["name"]

        if not isinstance(name, str) or not name.strip():
            raise HTTPException(
                status_code=400,
                detail="name cannot be empty"
            )

        data["name"] = name.strip()

    # Validate speed
    if "speed_limit_kph" in data:
        speed = data["speed_limit_kph"]

        if speed is not None and (
            isinstance(speed, bool)
            or not isinstance(speed, int)
            or not (0 <= speed <= 9223372036854775807)
        ):
            raise HTTPException(
                status_code=400,
                detail="speed_limit_kph must be a non-negative integer"
            )

    # Validate direction
    if "direction" in data:
        if data["direction"] not in ("both", "forward"):
            raise HTTPException(
                status_code=400,
                detail="direction must be 'both' or 'forward'"
            )

    # Validate is_oneway
    if "is_oneway" in data:
        if not isinstance(data["is_oneway"], bool):
            raise HTTPException(
                status_code=400,
                detail="is_oneway must be a boolean"
            )

    # Validate geometry if provided
    if "geom" in data:
        geom = data["geom"]

        if not isinstance(geom, dict):
            raise HTTPException(
                status_code=400,
                detail="geom must be a GeoJSON object"
            )

        if geom.get("type") != "LineString":
            raise HTTPException(
                status_code=400,
                detail="geom must be a LineString"
            )

        coordinates = geom.get("coordinates")

        if not isinstance(coordinates, list) or len(coordinates) < 2:
            raise HTTPException(
                status_code=400,
                detail="LineString requires at least two coordinates"
            )

        points = []

        for point in coordinates:
            if not isinstance(point, list) or len(point) != 2:
                raise HTTPException(
                    status_code=400,
                    detail="Each point must be [longitude, latitude]"
                )

            lon, lat = point

            if any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                for value in (lon, lat)
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Coordinates must be finite numbers"
                )

            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise HTTPException(
                    status_code=400,
                    detail="Coordinates outside WGS84 ranges"
                )

            points.append((lon, lat))

        if len(set(points)) < 2:
            raise HTTPException(
                status_code=400,
                detail="LineString must contain distinct points"
            )

    dao = RoadDAO(PG_DB_CONFIG["dsn"])

    road = dao.update_road(road_id, data)

    if road is None:
        raise HTTPException(
            status_code=404,
            detail="Road segment not found"
        )

    return road


# ==========================================
# DELETE /api/v1/road-segments/{road_id}/remove
# ==========================================
@router.delete("/road-segments/{road_id}/remove")
def delete_road_segment(road_id: int):

    if road_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="road_id must be a positive integer"
        )

    dao = RoadDAO(PG_DB_CONFIG["dsn"])

    deleted = dao.delete_road(road_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Road segment not found"
        )

    return {
        "message": "Road segment deleted successfully.",
        "road_id": road_id
    }