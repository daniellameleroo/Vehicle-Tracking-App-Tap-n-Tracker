import os

import requests


API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000/api/v1")
TIMEOUT = 60


def get(path, params=None):
    response = requests.get(f"{API_BASE_URL}{path}", params=params, timeout=TIMEOUT)
    return response.status_code, response.json()


def post(path, body):
    response = requests.post(f"{API_BASE_URL}{path}", json=body, timeout=TIMEOUT)
    return response.status_code, response.json()


def signup(username, password):
    return post("/auth/signup", {"username": username, "password": password})


def login(username, password):
    return post("/auth/login", {"username": username, "password": password})


def get_latest_pings(bbox=None):
    params = {}

    if bbox is not None:
        params["bbox"] = bbox

    return get("/location-pings/latest", params=params)


def get_parking_areas(bbox=None, limit=1000, offset=0):
    params = {
        "limit": limit,
        "offset": offset
        
    }
    return get("/parking-areas", params=params)

def get_parking_area_by_id(parking_area_id):
    return get(f"/parking-areas/{parking_area_id}")
    return get("/location-pings/latest", params=params)
