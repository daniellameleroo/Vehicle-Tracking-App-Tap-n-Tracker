from datetime import datetime, timezone
import json


def get_current_timestamp():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def parse_rfc3339(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("Timestamp must include a timezone.")
        return parsed.astimezone(timezone.utc).replace(tzinfo=None)
    except:
        raise ValueError("Invalid RFC 3339 timestamp.")

def format_rfc3339(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)

    return value.isoformat(timespec="seconds").replace("+00:00", "Z")

def format_geojson(value):
    if value is None:
        return None

    if isinstance(value, dict):
        return value

    return json.loads(value)

def parse_geojson(value: dict, expected_type: str):
    """Validate the GeoJSON geometry type and prepare it for PostGIS."""
    if not isinstance(value, dict):
        raise ValueError("Geometry must be a GeoJSON object.")

    if value.get("type") != expected_type:
        raise ValueError(f"Geometry must be a {expected_type}.")

    if "coordinates" not in value:
        raise ValueError("GeoJSON coordinates are required.")

    return json.dumps(value)