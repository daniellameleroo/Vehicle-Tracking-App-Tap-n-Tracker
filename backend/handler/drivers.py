from dao.drivers import DriverDAO, Driver
from utils.utils import parse_rfc3339, format_rfc3339
from fastapi import HTTPException
from psycopg2 import errors


TEXT_FIELDS = ("first_name", "last_name", "license_number")
ALL_FIELDS = (*TEXT_FIELDS, "hired_at")


class DriverHandler:

    def build_driver(self, row):
        row["hired_at"] = format_rfc3339(row["hired_at"])
        return row

    
    def clean_fields(self, driver : Driver):
        fields = {}

        for field in driver.model_fields_set:
            value = getattr(driver, field)

            if value is None:
                raise HTTPException(status_code = 422, detail = f"{field} cannot be null.")

            if field == "hired_at":
                try:
                    fields[field] = parse_rfc3339(value)
                except ValueError:
                    raise HTTPException(status_code = 422, detail = "hired_at must be an RFC 3339 timestamp with a timezone.")
            else:
                value = value.strip()

                if not value:
                    raise HTTPException(status_code = 422, detail = f"{field} cannot be empty.")

                fields[field] = value

        return fields

    def get_drivers(self, name, license_number, limit, offset):
        dao = DriverDAO()

        name = name.strip() if name else None
        license_number = license_number.strip() if license_number else None

        rows, count = dao.get_drivers(name, license_number, limit, offset)

        return {
            "items": [self.build_driver(row) for row in rows],
            "limit": limit,
            "offset": offset,
            "count": count,
        }

    def get_driver(self, driver_id):
        dao = DriverDAO()
        row = dao.get_driver(driver_id)

        if row is None:
            raise HTTPException(status_code = 404, detail = "Driver not found.")

        return self.build_driver(row)

    def create_driver(self, new_driver : Driver):
        missing = [field for field in ALL_FIELDS if field not in new_driver.model_fields_set]

        if missing:
            raise HTTPException(status_code = 400, detail = f"Missing required fields: {', '.join(missing)}.")

        fields = self.clean_fields(new_driver)
        dao = DriverDAO()

        try:
            row = dao.create_driver(fields)
        except errors.UniqueViolation:
            raise HTTPException(status_code = 409, detail = "license_number already exists.")

        return self.build_driver(row)

    def update_driver(self, driver_id, driver : Driver):
        if not driver.model_fields_set:
            raise HTTPException(status_code = 400, detail = "Request body has no fields to update.")

        fields = self.clean_fields(driver)
        dao = DriverDAO()

        try:
            row = dao.update_driver(driver_id, fields)
        except errors.UniqueViolation:
            raise HTTPException(status_code = 409, detail = "license_number already exists.")

        if row is None:
            raise HTTPException(status_code = 404, detail = "Driver not found.")

        return self.build_driver(row)

    def delete_driver(self, driver_id):
        dao = DriverDAO()

        try:
            deleted = dao.delete_driver(driver_id)
        except errors.ForeignKeyViolation:
            raise HTTPException(status_code = 409, detail = "Driver is referenced by a vehicle assignment.")

        if not deleted:
            raise HTTPException(status_code = 404, detail = "Driver not found.")

        return {"message": "Driver deleted successfully.", "driver_id": driver_id}
