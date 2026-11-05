from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
from psycopg2 import sql
from pydantic import BaseModel
from typing import Optional
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool



class Driver(BaseModel):
    first_name : Optional[str] = None
    last_name : Optional[str] = None
    license_number : Optional[str] = None
    hired_at : Optional[str] = None


COLUMNS = "driver_id, first_name, last_name, license_number, hired_at"


class DriverDAO:
    def __init__(self):
        self.pool = SimpleConnectionPool(POOL_CONFIG["minconn"],
                                         POOL_CONFIG["maxconn"],
                                         **PG_DB_CONFIG)

    def _contains(self, text):
        escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

        return f"%{escaped}%"

    def get_drivers(self, name, license_number, limit, offset):
        conditions = []
        params = []

        if name:
            conditions.append("(first_name ilike %s or last_name ilike %s)")
            params += [self._contains(name), self._contains(name)]

        if license_number:
            conditions.append("license_number ilike %s")
            params.append(self._contains(license_number))

        where = " where " + " and ".join(conditions) if conditions else ""

        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        cursor.execute("select count(*) from driver" + where, params)
        count = cursor.fetchone()[0]

        query = f"select {COLUMNS} from driver{where} order by driver_id limit %s offset %s;"
        cursor.execute(query, params + [limit, offset])
        rows = [dict(row) for row in cursor.fetchall()]

        cursor.close()
        self.pool.putconn(conn)

        return rows, count

    def get_driver(self, driver_id):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = f"select {COLUMNS} from driver where driver_id = %s;"
        cursor.execute(query, (driver_id,))
        row = cursor.fetchone()

        cursor.close()
        self.pool.putconn(conn)

        return dict(row) if row else None


    def create_driver(self, fields):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = f"""
                insert into
                driver (first_name, last_name, license_number, hired_at)
                values (%(first_name)s, %(last_name)s, %(license_number)s, %(hired_at)s)
                returning {COLUMNS};
                """

        try:
            cursor.execute(query, fields)
            row = dict(cursor.fetchone())
            conn.commit()
        finally:
            cursor.close()
            self.pool.putconn(conn)

        return row


    def update_driver(self, driver_id, fields):
        assignments = sql.SQL(", ").join(
            sql.SQL("{} = %s").format(sql.Identifier(column)) for column in fields
        )
        query = sql.SQL("update driver set {} where driver_id = %s returning " + COLUMNS).format(assignments)

        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        try:
            cursor.execute(query, [*fields.values(), driver_id])
            row = cursor.fetchone()
            row = dict(row) if row else None
            conn.commit()
        finally:
            cursor.close()
            self.pool.putconn(conn)

        return row


    def delete_driver(self, driver_id):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        try:
            cursor.execute("delete from driver where driver_id = %s;", (driver_id,))
            deleted = cursor.rowcount == 1
            conn.commit()
        finally:
            cursor.close()
            self.pool.putconn(conn)

        return deleted
