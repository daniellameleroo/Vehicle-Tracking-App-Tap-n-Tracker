from datetime import timezone

from fastapi import HTTPException
from dao.vehicle_assignment_dao import (
    VehicleAssignmentDAO,
    VehicleAssignmentCreate,
    VehicleAssignmentUpdate
)


class VehicleAssignmentHandler:
    @staticmethod
    def _positive_id(value: int, label: str):
        if value <= 0:
            raise HTTPException(status_code=400, detail=f"{label} must be positive")

    @staticmethod
    def _validate_dates(assigned_from, assigned_to):
        if assigned_to is None:
            return

        if assigned_from.tzinfo is None:
            assigned_from = assigned_from.replace(tzinfo=timezone.utc)
        if assigned_to.tzinfo is None:
            assigned_to = assigned_to.replace(tzinfo=timezone.utc)

        if assigned_to <= assigned_from:
            raise HTTPException(status_code=422, detail="assigned_to must be later than assigned_from")

    @staticmethod
    def _references_exist(dao, vehicle_id, driver_id):
        if vehicle_id is not None and not dao.vehicle_exists(vehicle_id):
            raise HTTPException(status_code=404, detail="Vehicle not found")
        if driver_id is not None and not dao.driver_exists(driver_id):
            raise HTTPException(status_code=404, detail="Driver not found")

    def get_all_assignments(self, limit=20, offset=0, vehicle_id=None, driver_id=None, active=None):
        return VehicleAssignmentDAO().get_all_assignments(
            limit=limit, offset=offset, vehicle_id=vehicle_id,
            driver_id=driver_id, active=active,
        )

    def get_assignment_by_id(self, assignment_id: int):
        self._positive_id(assignment_id, "assignment_id")
        result = VehicleAssignmentDAO().get_assignment_by_id(assignment_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Vehicle assignment not found")
        return result

    def create_assignment(self, new_assignment: VehicleAssignmentCreate):
        self._validate_dates(new_assignment.assigned_from, new_assignment.assigned_to)
        dao = VehicleAssignmentDAO()
        self._references_exist(dao, new_assignment.vehicle_id, new_assignment.driver_id)
        return dao.create_assignment(new_assignment)

    def update_assignment(self, assignment_id: int, data: VehicleAssignmentUpdate):
        self._positive_id(assignment_id, "assignment_id")

        
        fields = {field: getattr(data, field) for field in data.model_fields_set}
        for key in ("vehicle_id", "driver_id", "assigned_from"):
            if key in fields and fields[key] is None:
                raise HTTPException(status_code=422, detail=f"{key} cannot be null")

        dao = VehicleAssignmentDAO()
        current = dao.get_assignment_by_id(assignment_id)
        if current is None:
            raise HTTPException(status_code=404, detail="Vehicle assignment not found")

        self._validate_dates(
            fields.get("assigned_from", current.assigned_from),
            fields.get("assigned_to", current.assigned_to),
        )
        self._references_exist(dao, fields.get("vehicle_id"), fields.get("driver_id"))

        result = dao.update_assignment(assignment_id, fields)
        if result is None:
            raise HTTPException(status_code=404, detail="Vehicle assignment not found")
        return result

    def delete_assignment(self, assignment_id: int):
        self._positive_id(assignment_id, "assignment_id")
        if not VehicleAssignmentDAO().delete_assignment(assignment_id):
            raise HTTPException(status_code=404, detail="Vehicle assignment not found")
        return {"message": "Vehicle assignment deleted successfully.", "assignment_id": assignment_id}
