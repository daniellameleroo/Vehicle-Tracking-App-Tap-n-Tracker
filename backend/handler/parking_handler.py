import math

from fastapi import HTTPException

from dao.parking_dao import (
    ParkingDAO,
    ParkingAreaCreate,
    ParkingAreaUpdate
)


class ParkingHandler:

    # ==========================================
    # VALIDATE PARKING AREA ID
    # ==========================================

    @staticmethod
    def validate_id(parking_area_id):

        if (
            type(parking_area_id) is not int
            or parking_area_id <= 0
        ):
            raise HTTPException(
                status_code=400,
                detail="parking_area_id must be a positive integer"
            )

    # ==========================================
    # VALIDATE PAGINATION
    # ==========================================

    @staticmethod
    def validate_pagination(limit, offset):

        if (
            type(limit) is not int
            or limit < 0
            or limit > 1000
        ):
            raise HTTPException(
                status_code=400,
                detail="limit must be between 0 and 1000"
            )

        if type(offset) is not int or offset < 0 or offset > 2**63 - 1:
            raise HTTPException(
                status_code=400,
                detail="offset must be non-negative"
            )

    # ==========================================
    # VALIDATE BBOX
    # ==========================================

    @staticmethod
    def validate_bbox(bbox):

        if bbox is None or bbox == "":
            return None

        if not isinstance(bbox, str):
            raise HTTPException(
                status_code=400,
                detail="bbox must be a string"
            )

        try:
            coordinates = bbox.split(",")

            if len(coordinates) != 4:
                raise ValueError()

            values = tuple(
                float(value.strip())
                for value in coordinates
            )

        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=(
                    "bbox must contain four numeric values: "
                    "minLon,minLat,maxLon,maxLat"
                )
            )

        if not all(math.isfinite(v) for v in values):
            raise HTTPException(
                status_code=400,
                detail="bbox coordinates must be finite"
            )

        min_lon, min_lat, max_lon, max_lat = values

        if not (
            -180 <= min_lon <= 180
            and -180 <= max_lon <= 180
        ):
            raise HTTPException(
                status_code=400,
                detail="Longitude must be between -180 and 180"
            )

        if not (
            -90 <= min_lat <= 90
            and -90 <= max_lat <= 90
        ):
            raise HTTPException(
                status_code=400,
                detail="Latitude must be between -90 and 90"
            )

        if min_lon >= max_lon or min_lat >= max_lat:
            raise HTTPException(
                status_code=400,
                detail="bbox minimums must be less than maximums"
            )

        return values

    # ==========================================
    # CREATE PARKING AREA
    # ==========================================

    def create_parking_area(
        self,
        new_parking: ParkingAreaCreate
    ):

        try:
            return ParkingDAO().create_parking_area(
                new_parking
            )

        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error)
            ) from error

    # ==========================================
    # GET ALL PARKING AREAS
    # ==========================================

    def get_all_parking_areas(
        self,
        limit=20,
        offset=0,
        name=None,
        bbox=None
    ):

        self.validate_pagination(limit, offset)

        parsed_bbox = self.validate_bbox(bbox)

        return ParkingDAO().get_all_parking_areas(
            limit=limit,
            offset=offset,
            name=name,
            bbox=parsed_bbox
        )

    # ==========================================
    # GET PARKING AREA BY ID
    # ==========================================

    def get_parking_area_by_id(
        self,
        parking_area_id
    ):

        self.validate_id(parking_area_id)

        parking = ParkingDAO().get_parking_area_by_id(
            parking_area_id
        )

        if parking is None:
            raise HTTPException(
                status_code=404,
                detail="Parking area not found"
            )

        return parking

    # ==========================================
    # UPDATE PARKING AREA
    # ==========================================

    def update_parking_area(
        self,
        parking_area_id,
        parking_data: ParkingAreaUpdate
    ):

        self.validate_id(parking_area_id)

        try:
            parking = ParkingDAO().update_parking_area(
                parking_area_id,
                parking_data
            )

        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error)
            ) from error

        if parking is None:
            raise HTTPException(
                status_code=404,
                detail="Parking area not found"
            )

        return parking

    # ==========================================
    # DELETE PARKING AREA
    # ==========================================

    def delete_parking_area(
        self,
        parking_area_id
    ):

        self.validate_id(parking_area_id)

        deleted = ParkingDAO().delete_parking_area(
            parking_area_id
        )

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Parking area not found"
            )

        return {
            "message": "Parking area deleted successfully.",
            "parking_area_id": parking_area_id
        }
