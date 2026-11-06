"""Road Segment DAO. Requires the database identity migration to be applied.

SQL is deliberately qualified with public until the team's projectfall2026 migration.
"""

import json

import psycopg
from psycopg import sql


class RoadDAO:
    def __init__(self, database_url):
        self.database_url = database_url

    @staticmethod
    def _full_road(row):
        if row is None:
            return None
        return {
            "road_id": row[0],
            "name": row[1],
            "speed_limit_kph": row[2],
            "is_oneway": row[3],
            "direction": row[4],
            "geom": json.loads(row[5]) if row[5] else None,
            "created_at": row[6].isoformat() + "Z" if row[6] else None,
        }

    _FULL_ROAD_COLUMNS = """
        road_id, name, speed_limit_kph, is_oneway, direction,
        ST_AsGeoJSON(geom), created_at
    """

    def get_road_by_id(self, road_id):
        query = f"""
            SELECT road_id, name, speed_limit_kph, ST_AsGeoJSON(geom), created_at
            FROM public.road_segment
            WHERE road_id = %s
        """
        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(query, (road_id,))
                row = cur.fetchone()
        if row is None:
            return None
        return {
            "road_id": row[0],
            "name": row[1],
            "speed_limit_kph": row[2],
            "geom": json.loads(row[3]) if row[3] else None,
            "created_at": row[4].isoformat() + "Z" if row[4] else None,
        }

    def _filtered_roads(self, limit, offset, name, min_speed_kph, max_speed_kph, bbox=None, *, geojson=False):
        conditions = []
        params = []
        if name:
            conditions.append("name ILIKE %s")
            params.append(f"%{name}%")
        if min_speed_kph is not None:
            conditions.append("speed_limit_kph >= %s")
            params.append(min_speed_kph)
        if max_speed_kph is not None:
            conditions.append("speed_limit_kph <= %s")
            params.append(max_speed_kph)
        if bbox is not None:
            if geojson:
                raise ValueError("GeoJSON endpoint does not accept bbox")
            conditions.append("ST_Intersects(geom, ST_MakeEnvelope(%s, %s, %s, %s, 4326))")
            params.extend(bbox)
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        cols = self._FULL_ROAD_COLUMNS if geojson else "road_id, name, speed_limit_kph, created_at"
        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM public.road_segment" + where, params)
                total = cur.fetchone()[0]
                cur.execute(
                    "SELECT " + cols + " FROM public.road_segment" + where +
                    " ORDER BY road_id LIMIT %s OFFSET %s",
                    params + [limit, offset],
                )
                rows = cur.fetchall()
        return rows, total

    def get_all_roads(self, limit=20, offset=0, name=None,
                      min_speed_kph=None, max_speed_kph=None, bbox=None):
        rows, total = self._filtered_roads(limit, offset, name, min_speed_kph, max_speed_kph, bbox)
        return {
            "items": [
                {
                    "road_id": row[0], "name": row[1],
                    "speed_limit_kph": row[2],
                    "created_at": row[3].isoformat() + "Z" if row[3] else None,
                }
                for row in rows
            ],
            "limit": limit,
            "offset": offset,
            "count": total,
        }

    def create_road(self, data):
        # road_id is intentionally omitted: PostgreSQL IDENTITY generates it.
        query = """
            INSERT INTO public.road_segment
                (name, speed_limit_kph, is_oneway, direction, geom, created_at)
            VALUES
                (%s, %s, %s, %s,
                 ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326), CURRENT_TIMESTAMP)
            RETURNING road_id
        """
        parameters = (
            data["name"], data.get("speed_limit_kph"),
            data.get("is_oneway", False), data.get("direction", "both"),
            json.dumps(data["geom"]),
        )
        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(query, parameters)
                road_id = cur.fetchone()[0]
                cur.execute(
                    "SELECT " + self._FULL_ROAD_COLUMNS +
                    " FROM public.road_segment WHERE road_id = %s",
                    (road_id,),
                )
                row = cur.fetchone()
        return self._full_road(row)

    def update_road(self, road_id, data):
        allowed = ("name", "speed_limit_kph", "is_oneway", "direction", "geom")
        updates, params = [], []
        for field in allowed:
            if field not in data:
                continue
            if field == "geom":
                updates.append(sql.SQL("geom = ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)"))
                params.append(json.dumps(data["geom"]))
            else:
                updates.append(sql.SQL("{} = %s").format(sql.Identifier(field)))
                params.append(data[field])
        if not updates:
            raise ValueError("No fields to update")
        query = sql.SQL("UPDATE public.road_segment SET {} WHERE road_id = %s RETURNING road_id").format(
            sql.SQL(", ").join(updates)
        )
        params.append(road_id)
        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                if cur.fetchone() is None:
                    return None
                cur.execute(
                    "SELECT " + self._FULL_ROAD_COLUMNS +
                    " FROM public.road_segment WHERE road_id = %s",
                    (road_id,),
                )
                row = cur.fetchone()
        return self._full_road(row)

    def delete_road(self, road_id):
        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM public.road_segment WHERE road_id = %s RETURNING road_id", (road_id,))
                deleted = cur.fetchone()
        return deleted is not None

    def get_roads_geojson(self, limit=15000, offset=0, name=None,
                          min_speed_kph=None, max_speed_kph=None):
        rows, total = self._filtered_roads(
            limit, offset, name, min_speed_kph, max_speed_kph, geojson=True
        )
        return {
            "type": "FeatureCollection",
            "count": total,
            "limit": limit,
            "offset": offset,
            "features": [
                {
                    "type": "Feature",
                    "geometry": json.loads(row[5]) if row[5] else None,
                    "properties": {
                        "road_id": row[0], "name": row[1],
                        "speed_limit_kph": row[2], "is_oneway": row[3],
                        "direction": row[4],
                        "created_at": row[6].isoformat() + "Z" if row[6] else None,
                    },
                }
                for row in rows
            ],
        }
