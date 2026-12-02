import hashlib
import hmac
import os

from fastapi import HTTPException
from psycopg2 import errors

from dao.users import UserDAO, UserAuth
from utils.utils import format_rfc3339

ITERATIONS = 100_000

def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"

def verify_password(password, stored_password):
    salt_hex, digest_hex = stored_password.split('$')
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), ITERATIONS)
    return hmac.compare_digest(digest.hex(), digest_hex)

class AuthHandler:
    def check_fields(self, user: UserAuth):
        if not user.username or not user.password:
            raise HTTPException(status_code=400, detail="Username and password are required.")

        username = user.username.strip()

        if not username: 
            raise HTTPException(status_code=400, detail="Username cannot be empty or whitespace.")

        return username

    def signup(self, new_user: UserAuth):
        username = self.check_fields(new_user)

        if len(new_user.password) < 6:
            raise HTTPException(status_code=400, detail="Password must be at least 6 characters long.")

        try: 
            user = UserDAO().create_user(username, hash_password(new_user.password))
        except errors.UniqueViolation:
            raise HTTPException(status_code=409, detail="Username already exists.")

        user['created_at'] = format_rfc3339(user['created_at'])
        return user

    def login(self, credentials: UserAuth):
        username = self.check_fields(credentials)
        user = UserDAO().get_user(username)

        if user is None or not verify_password(credentials.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail= "Invalid username or password.")

        return {"message": "Login successful", "user_id": user["user_id"], "username": user["username"]}