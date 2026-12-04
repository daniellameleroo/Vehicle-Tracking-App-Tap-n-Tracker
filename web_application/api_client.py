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
