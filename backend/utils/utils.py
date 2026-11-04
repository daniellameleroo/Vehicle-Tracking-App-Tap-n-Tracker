from datetime import datetime, timezone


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