import math

from fastapi import HTTPException

from dao.road_dao import RoadDAO, Road, RoadUpdate


class RoadHandler:

    # ==========================================
    # GET /api/v1/road-segments
    # ==========================================

    def get_all_roads(
        self,
        limit=20,
        offset=0,
        name=None,
        min_speed_kph=None,
        max_speed_kph=None,
        bbox=None
    ):

        if limit < 1 or limit > 1000:
            raise HTTPException(
                status_code=400,
                detail="limit must be between 1 and 1000"
            )

        if offset < 0:
            raise HTTPException(
                status_code=400,
                detail="offset cannot be negative"
            )

        if min_speed_kph is not None:
            if min_speed_kph < 0:
                raise HTTPException(
                    status_code=400,
                    detail="min_speed_kph cannot be negative"
                )

        if max_speed_kph is not None:
            if max_speed_kph < 0:
                raise HTTPException(
                    status_code=400,
                    detail="max_speed_kph cannot be negative"
                )

        if (
            min_speed_kph is not None
            and max_speed_kph is not None
            and min_speed_kph > max_speed_kph
        ):
            raise HTTPException(
                status_code=400,
                detail="min_speed_kph cannot exceed max_speed_kph"
            )

        if bbox is not None:
            bbox = self.validate_bbox(bbox)

        dao = RoadDAO()

        return dao.get_all_roads(
            limit=limit,
            offset=offset,
            name=name,
            min_speed_kph=min_speed_kph,
            max_speed_kph=max_speed_kph,
            bbox=bbox
        )

    # ==========================================
    # GET /api/v1/road-segments/{road_id}
    # ==========================================

    def get_road_by_id(self, road_id: int):

        if road_id <= 0:
            raise HTTPException(
                status_code=400,
                detail="road_id must be a positive integer"
            )

        dao = RoadDAO()

        road = dao.get_road_by_id(road_id)

        if road is None:
            raise HTTPException(
                status_code=404,
                detail="Road segment not found"
            )

        return road

    # ==========================================
    # POST /api/v1/road-segments
    # ==========================================

    def create_road(self, new_road: Road):

        dao = RoadDAO()

        return dao.create_road(new_road)

    # ==========================================
    # PUT /api/v1/road-segments/{road_id}
    # ==========================================

    def update_road(
        self,
        road_id: int,
        road_data: RoadUpdate
    ):

        if road_id <= 0:
            raise HTTPException(
                status_code=400,
                detail="road_id must be a positive integer"
            )

        updates = road_data.model_dump(exclude_unset=True)

        if not updates:
            raise HTTPException(
                status_code=400,
                detail="At least one field must be provided"
            )

        # Reject explicit nulls for required values.
        for field in (
            "name",
            "is_oneway",
            "direction",
            "geom"
        ):
            if field in updates and updates[field] is None:
                raise HTTPException(
                    status_code=400,
                    detail=f"{field} cannot be null"
                )

        dao = RoadDAO()

        result = dao.update_road(
            road_id,
            road_data
        )

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="Road segment not found"
            )

        return result

    # ==========================================
    # DELETE /api/v1/road-segments/{road_id}/remove
    # ==========================================

    def delete_road(self, road_id: int):

        if road_id <= 0:
            raise HTTPException(
                status_code=400,
                detail="road_id must be a positive integer"
            )

        dao = RoadDAO()

        deleted = dao.delete_road(road_id)

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Road segment not found"
            )

        return {
            "message": "Road segment deleted successfully",
            "road_id": road_id
        }

    # ==========================================
    # GET /api/v1/road-segments/geojson
    # ==========================================

    def get_roads_geojson(
        self,
        limit=15000,
        offset=0,
        name=None,
        min_speed_kph=None,
        max_speed_kph=None
    ):

        if limit < 1 or limit > 15000:
            raise HTTPException(
                status_code=400,
                detail="limit must be between 1 and 15000"
            )

        if offset < 0:
            raise HTTPException(
                status_code=400,
                detail="offset cannot be negative"
            )

        if min_speed_kph is not None and min_speed_kph < 0:
            raise HTTPException(
                status_code=400,
                detail="min_speed_kph cannot be negative"
            )

        if max_speed_kph is not None and max_speed_kph < 0:
            raise HTTPException(
                status_code=400,
                detail="max_speed_kph cannot be negative"
            )

        if (
            min_speed_kph is not None
            and max_speed_kph is not None
            and min_speed_kph > max_speed_kph
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid speed range"
            )

        dao = RoadDAO()

        return dao.get_roads_geojson(
            limit=limit,
            offset=offset,
            name=name,
            min_speed_kph=min_speed_kph,
            max_speed_kph=max_speed_kph
        )

    # ==========================================
    # BBOX VALIDATION
    # ==========================================

    @staticmethod
    def validate_bbox(bbox):

        if len(bbox) != 4:
            raise HTTPException(
                status_code=400,
                detail="bbox requires four coordinates"
            )

        min_lon, min_lat, max_lon, max_lat = bbox

        if not all(
            type(value) in (int, float)
            and math.isfinite(value)
            for value in bbox
        ):
            raise HTTPException(
                status_code=400,
                detail="bbox coordinates must be finite numbers"
            )

        if not (
            -180 <= min_lon <= 180
            and -180 <= max_lon <= 180
            and -90 <= min_lat <= 90
            and -90 <= max_lat <= 90
        ):
            raise HTTPException(
                status_code=400,
                detail="bbox coordinates out of range"
            )

        if min_lon > max_lon or min_lat > max_lat:
            raise HTTPException(
                status_code=400,
                detail="Invalid bbox coordinate order"
            )

        return tuple(bbox)
