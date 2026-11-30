from config.dbconfig import PG_DB_CONFIG, POOL_CONFIG
from pydantic import BaseModel
from typing import Optional
from psycopg2.extras import DictCursor
from psycopg2.pool import SimpleConnectionPool


class UserAuth(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None


class UserDAO:
    def __init__(self):
        self.pool = SimpleConnectionPool(POOL_CONFIG["minconn"],
                                            POOL_CONFIG["maxconn"],
                                            **PG_DB_CONFIG)
    
    def get_user(self, username):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = "select user_id, username, password_hash from users where username = %s;"
        cursor.execute(query, (username,))
        row = cursor.fetchone()

        cursor.close()
        self.pool.putconn(conn)

        return dict(row) if row else None

    def create_user(self, username, password_hash):
        conn = self.pool.getconn()
        cursor = conn.cursor(cursor_factory=DictCursor)

        query = """
                 insert into users (username, password_hash)
                 values (%s, %s)
                 returning user_id, username, created_at;
                """

        try:
            cursor.execute(query, (username, password_hash))
            row = dict(cursor.fetchone())
            conn.commit()
        finally: 
            cursor.close()
            self.pool.putconn(conn)

        return row