import json
import math


class GeometryUtils:

    # ==========================================
    # DECODE: GeoJSON text -> Python dictionary
    # ==========================================
    @staticmethod
    def decode_geometry(geom):
        if geom is None:
            return None

        if isinstance(geom, dict):
            return geom

        if isinstance(geom, str):
            return json.loads(geom)

        raise ValueError("Geometry must be GeoJSON text or a dictionary")

    # ==========================================
    # ENCODE: Python dictionary -> GeoJSON text
    # ==========================================
    @staticmethod
    def encode_geometry(geom):
        if not isinstance(geom, dict):
            raise ValueError("Geometry must be a dictionary")

        return json.dumps(geom, allow_nan=False)

    # ==========================================
    # INTERNAL: Validate lon/lat coordinates
    # ==========================================
    @staticmethod
    def _validate_coordinates(coords):
        if not isinstance(coords, (list, tuple)) or len(coords) != 2:
            raise ValueError(
                "Coordinates must contain [longitude, latitude]"
            )

        lon, lat = coords

        if (
            type(lon) not in (int, float)
            or type(lat) not in (int, float)
            or not math.isfinite(lon)
            or not math.isfinite(lat)
        ):
            raise ValueError("Coordinates must be finite numbers")

        if not (-180 <= lon <= 180):
            raise ValueError("Longitude must be between -180 and 180")

        if not (-90 <= lat <= 90):
            raise ValueError("Latitude must be between -90 and 90")

        return [lon, lat]

    # ==========================================
    # VALIDATE: GeoJSON Point
    # ==========================================
    @staticmethod
    def validate_point(geom):
        if not isinstance(geom, dict):
            raise ValueError("Geometry must be a GeoJSON object")

        if geom.get("type") != "Point":
            raise ValueError("Geometry must be a Point")

        coords = GeometryUtils._validate_coordinates(
            geom.get("coordinates")
        )

        return {
            "type": "Point",
            "coordinates": coords
        }

    # ==========================================
    # VALIDATE: GeoJSON LineString
    # ==========================================
    @staticmethod
    def validate_linestring(geom):
        if not isinstance(geom, dict):
            raise ValueError("Geometry must be a GeoJSON object")

        if geom.get("type") != "LineString":
            raise ValueError("Geometry must be a LineString")

        coords = geom.get("coordinates")

        if not isinstance(coords, list) or len(coords) < 2:
            raise ValueError(
                "LineString requires at least two positions"
            )

        validated_coords = [
            GeometryUtils._validate_coordinates(point)
            for point in coords
        ]

        if len(set(tuple(p) for p in validated_coords)) < 2:
            raise ValueError(
                "LineString requires at least two distinct positions"
            )

        return {
            "type": "LineString",
            "coordinates": validated_coords
        }
