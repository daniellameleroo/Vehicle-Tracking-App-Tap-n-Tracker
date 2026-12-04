import math

from fastapi import HTTPException
from dao.ping_dao import PingDAO, PingCreate, PingUpdate


class PingHandler:
    @staticmethod
    def _positive_id(value: int, label: str):
        if value <= 0:
            raise HTTPException(status_code=400, detail=f"{label} must be positive")

    @staticmethod
    def _validate_times(from_ts, to_ts):
        for label, value in (("from_ts", from_ts), ("to_ts", to_ts)):
            if value is not None and (value.tzinfo is None or value.utcoffset() is None):
                raise HTTPException(status_code=400, detail=f"{label} must include a timezone")
        if from_ts is not None and to_ts is not None and from_ts > to_ts:
            raise HTTPException(status_code=400, detail="from_ts cannot exceed to_ts")

    @staticmethod
    def _validate_bbox(bbox):
        if bbox is None:
            return None
        if len(bbox) != 4 or not all(
            type(x) in (int, float) and math.isfinite(x) for x in bbox
        ):
            raise HTTPException(status_code=400, detail="bbox needs four finite coordinates")
        a, b, c, d = bbox
        if not (-180 <= a <= c <= 180 and -90 <= b <= d <= 90):
            raise HTTPException(status_code=400, detail="Invalid bbox coordinate order or range")
        return (a, b, c, d)

    @staticmethod
    def _pagination(limit, offset):
        if not (0 <= limit <= 1000) or offset < 0:
            raise HTTPException(status_code=400, detail="Invalid limit or offset")

    def get_all_pings(
        self, limit=100, offset=0, vehicle_id=None,
        from_ts=None, to_ts=None, bbox=None,
    ):
        self._pagination(limit, offset)
        if vehicle_id is not None:
            self._positive_id(vehicle_id, "vehicle_id")
        self._validate_times(from_ts, to_ts)
        return PingDAO().get_all_pings(
            limit=limit, offset=offset, vehicle_id=vehicle_id,
            from_ts=from_ts, to_ts=to_ts,
            bbox=self._validate_bbox(bbox),
        )

    def get_ping_by_id(self, ping_id: int):
        self._positive_id(ping_id, "ping_id")
        result = PingDAO().get_ping_by_id(ping_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Location ping not found")
        return result

    def create_ping(self, new_ping: PingCreate):
        dao = PingDAO()
        if not dao.vehicle_exists(new_ping.vehicle_id):
            raise HTTPException(status_code=404, detail="Vehicle not found")
        return dao.create_ping(new_ping)

    def update_ping(self, ping_id: int, data: PingUpdate):
        self._positive_id(ping_id, "ping_id")
        dao = PingDAO()
        if data.vehicle_id is not None and not dao.vehicle_exists(data.vehicle_id):
            raise HTTPException(status_code=404, detail="Vehicle not found")
        result = dao.update_ping(ping_id, data)
        if result is None:
            raise HTTPException(status_code=404, detail="Location ping not found")
        return result

    def delete_ping(self, ping_id: int):
        self._positive_id(ping_id, "ping_id")
        if not PingDAO().delete_ping(ping_id):
            raise HTTPException(status_code=404, detail="Location ping not found")
        return {"message": "Location ping deleted successfully.", "ping_id": ping_id}

    def get_vehicle_pings(self, vehicle_id: int, limit=100, offset=0, from_ts=None, to_ts=None):
        self._positive_id(vehicle_id, "vehicle_id")
        self._pagination(limit, offset)
        self._validate_times(from_ts, to_ts)
        dao = PingDAO()
        if not dao.vehicle_exists(vehicle_id):
            raise HTTPException(status_code=404, detail="Vehicle not found")
        return dao.get_vehicle_pings(vehicle_id, limit=limit, offset=offset, from_ts=from_ts, to_ts=to_ts)

    # ==========================================
    # GET /api/v1/location-pings/daily-count
    # ==========================================
    
    def get_daily_ping_count(self):
        dao = PingDAO()
        return PingDAO().get_daily_ping_count()
     
    # ==========================================
    # GET /api/v1/location-pings/latest
    # ==========================================

    def get_latest_pings(self, bbox=None):
        """
        Retrieve the latest location ping for each vehicle.
        Validate bbox before querying the database.
        """

        parsed_bbox = None

        if bbox is not None:
            try:
                coordinates = [
                    float(value.strip())
                    for value in bbox.split(",")
                ]
            except (ValueError, AttributeError):
                raise HTTPException(
                    status_code=400,
                    detail="bbox must contain four numeric coordinates"
                )

            if len(coordinates) != 4:
                raise HTTPException(
                    status_code=400,
                    detail="bbox must contain exactly four coordinates"
                )

            parsed_bbox = self._validate_bbox(coordinates)

            min_lon, min_lat, max_lon, max_lat = parsed_bbox

            if min_lon >= max_lon or min_lat >= max_lat:
                raise HTTPException(
                    status_code=400,
                    detail="bbox minimum coordinates must be less than maximum coordinates"
                )

        return PingDAO().get_latest_pings(
            bbox=parsed_bbox
        )
