
import math
from html import escape

import folium
import streamlit as st
from streamlit_folium import st_folium

from api_client import get_latest_pings


# ==========================================
# BBOX VALIDATION
# ==========================================

def validate_bbox(values):
    if not any(value.strip() for value in values):
        return None

    if not all(value.strip() for value in values):
        raise ValueError(
            "All four bbox coordinates are required."
        )

    try:
        min_lon, min_lat, max_lon, max_lat = [
            float(value) for value in values
        ]
    except ValueError:
        raise ValueError(
            "All bbox coordinates must be numeric."
        )

    coords = (min_lon, min_lat, max_lon, max_lat)

    if not all(math.isfinite(x) for x in coords):
        raise ValueError("Coordinates must be finite.")

    if not (-180 <= min_lon < max_lon <= 180):
        raise ValueError("Invalid longitude range.")

    if not (-90 <= min_lat < max_lat <= 90):
        raise ValueError("Invalid latitude range.")

    return ",".join(str(x) for x in coords)


def clear_filter():
    st.session_state["latest_bbox"] = None

    for key in (
        "latest_min_lon",
        "latest_min_lat",
        "latest_max_lon",
        "latest_max_lat",
    ):
        st.session_state[key] = ""


# ==========================================
# PAGE
# ==========================================

st.title("Latest Vehicle Pings")

st.write(
    "View each vehicle's most recent location. "
    "Click a marker to display its details."
)

if "latest_bbox" not in st.session_state:
    st.session_state["latest_bbox"] = None


# ==========================================
# BOUNDING BOX FILTER
# ==========================================

st.subheader("Bounding Box Filter")

st.caption(
    "Example: -67.5, 17.5, -65.0, 18.6"
)

with st.form("latest_pings_bbox_form"):

    col1, col2 = st.columns(2)

    with col1:
        min_lon = st.text_input(
            "Min Longitude",
            key="latest_min_lon",
            placeholder="-67.5"
        )
        max_lon = st.text_input(
            "Max Longitude",
            key="latest_max_lon",
            placeholder="-65.0"
        )

    with col2:
        min_lat = st.text_input(
            "Min Latitude",
            key="latest_min_lat",
            placeholder="17.5"
        )
        max_lat = st.text_input(
            "Max Latitude",
            key="latest_max_lat",
            placeholder="18.6"
        )

    apply_filter = st.form_submit_button("Apply Filter")

st.button(
    "Clear Filter",
    on_click=clear_filter
)

if apply_filter:
    try:
        st.session_state["latest_bbox"] = validate_bbox(
            [min_lon, min_lat, max_lon, max_lat]
        )
    except ValueError as error:
        st.error(str(error))
        st.stop()


# ==========================================
# GET DATA THROUGH REST API
# ==========================================

try:
    status, data = get_latest_pings(
        bbox=st.session_state["latest_bbox"]
    )
except Exception as error:
    st.error(f"REST API connection failed: {error}")
    st.stop()

if status != 200:
    detail = (
        data.get("detail", "Unknown error")
        if isinstance(data, dict)
        else "Invalid API response"
    )
    st.error(f"API error ({status}): {detail}")
    st.stop()

if not isinstance(data, dict):
    st.error("Invalid API response.")
    st.stop()

items = data.get("items")

if not isinstance(items, list):
    st.error("The API did not return an items list.")
    st.stop()

vehicle_ids = [item["vehicle_id"] for item in items]

if len(vehicle_ids) != len(set(vehicle_ids)):
    st.error("Duplicate vehicle IDs detected.")
    st.stop()

st.write(f"Showing {len(items)} latest vehicle pings.")

if not items:
    st.info("No vehicles found in the selected area.")
    st.stop()


# ==========================================
# PREPARE MAP MARKERS
# ==========================================

markers = []

for item in items:
    geom = item.get("geom") or {}

    if geom.get("type") != "Point":
        st.error("Invalid geometry returned by the API.")
        st.stop()

    coords = geom.get("coordinates", [])

    if len(coords) < 2:
        st.error("Missing location coordinates.")
        st.stop()

    lon, lat = coords[:2]

    if not all(
        isinstance(x, (int, float))
        and not isinstance(x, bool)
        and math.isfinite(x)
        for x in (lon, lat)
    ):
        st.error("Invalid location coordinates.")
        st.stop()

    markers.append((item, lat, lon))


# ==========================================
# FOLIUM MAP
# ==========================================

center_lat = sum(lat for _, lat, _ in markers) / len(markers)
center_lon = sum(lon for _, _, lon in markers) / len(markers)

vehicle_map = folium.Map(
    location=[center_lat, center_lon],
    zoom_start=11,
    tiles="OpenStreetMap"
)

bounds = []

for item, lat, lon in markers:
    bounds.append([lat, lon])

    vehicle_id = escape(str(item["vehicle_id"]))
    plate = escape(str(item["plate_number"]))
    ping_id = escape(str(item["ping_id"]))
    timestamp = escape(str(item["ts"]))
    speed = escape(str(item["speed_kph"]))

    popup_html = f"""
    <div style="min-width: 220px;">
        <b>Vehicle ID:</b> {vehicle_id}<br>
        <b>Plate Number:</b> {plate}<br>
        <b>Ping ID:</b> {ping_id}<br>
        <b>Timestamp:</b> {timestamp}<br>
        <b>Speed:</b> {speed} km/h
    </div>
    """

    folium.Marker(
        location=[lat, lon],
        tooltip=f"Vehicle {vehicle_id}",
        popup=folium.Popup(
            popup_html,
            max_width=300
        ),
        icon=folium.Icon(
            color="blue",
            icon="car",
            prefix="fa"
        )
    ).add_to(vehicle_map)

if len(bounds) > 1:
    vehicle_map.fit_bounds(bounds)

st_folium(
    vehicle_map,
    height=550,
    width=None,
    returned_objects=[]
)


# ==========================================
# TABLE - SAME ITEMS AS MAP
# ==========================================

st.subheader("Latest Vehicle Pings Table")

table_rows = []

for item in items:
    table_rows.append({
        "Vehicle ID": item["vehicle_id"],
        "Plate Number": item["plate_number"],
        "Ping ID": item["ping_id"],
        "Timestamp": item["ts"],
        "Speed (km/h)": item["speed_kph"]
    })

st.dataframe(
    table_rows,
    use_container_width=True,
    hide_index=True
)
