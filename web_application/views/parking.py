
import math
import json
from html import escape

import folium
import streamlit as st
from streamlit_folium import st_folium

from api_client import get_parking_areas, get_parking_area_by_id


# ==========================================
# BBOX VALIDATION
# ==========================================

def validate_bbox(values):
    if not any(value.strip() for value in values):
        return None

    if not all(value.strip() for value in values):
        raise ValueError("All four bbox coordinates are required.")

    try:
        min_lon, min_lat, max_lon, max_lat = [
            float(value) for value in values
        ]
    except ValueError:
        raise ValueError("All coordinates must be numeric.")

    coords = (min_lon, min_lat, max_lon, max_lat)

    if not all(math.isfinite(x) for x in coords):
        raise ValueError("Coordinates must be finite.")

    if not (-180 <= min_lon < max_lon <= 180):
        raise ValueError("Invalid longitude range.")

    if not (-90 <= min_lat < max_lat <= 90):
        raise ValueError("Invalid latitude range.")

    return ",".join(str(x) for x in coords)


def clear_filter():
    st.session_state["parking_bbox"] = None

    for key in (
        "parking_min_lon",
        "parking_min_lat",
        "parking_max_lon",
        "parking_max_lat"
    ):
        st.session_state[key] = ""


# ==========================================
# API DATA HELPERS
# ==========================================

@st.cache_data(ttl=60, show_spinner=False)
def fetch_parking_details(parking_area_id):
    status, data = get_parking_area_by_id(parking_area_id)

    if status != 200 or not isinstance(data, dict):
        raise RuntimeError(
            f"Could not retrieve parking area {parking_area_id}"
        )

    return data


def fetch_all_parking_areas(bbox):
    items = []
    offset = 0
    limit = 1000

    while True:
        status, data = get_parking_areas(
            bbox=bbox,
            limit=limit,
            offset=offset
        )

        if status != 200:
            detail = (
                data.get("detail", "Unknown error")
                if isinstance(data, dict)
                else "Invalid response"
            )
            raise RuntimeError(f"API error {status}: {detail}")

        if not isinstance(data, dict):
            raise RuntimeError("Invalid parking list response.")

        batch = data.get("items")

        if not isinstance(batch, list):
            raise RuntimeError("The API did not return an items list.")

        items.extend(batch)

        if not batch or len(batch) < limit:
            break

        offset += len(batch)

    return items


def polygon_points(geometry):
    """Extract latitude/longitude pairs from GeoJSON rings."""
    points = []

    polygons = (
        [geometry["coordinates"]]
        if geometry["type"] == "Polygon"
        else geometry["coordinates"]
    )

    for polygon in polygons:
        for ring in polygon:
            for lon, lat, *rest in ring:
                points.append([lat, lon])

    return points


# ==========================================
# PARKING AREAS PAGE
# ==========================================

st.title("Parking Areas Map")

st.write(
    "Select a parking polygon to view its ID and capacity."
)

if "parking_bbox" not in st.session_state:
    st.session_state["parking_bbox"] = None


# ==========================================
# BOUNDING BOX FORM
# ==========================================

st.subheader("Bounding Box Filter")

st.caption("Example: -67.16, 18.19, -67.12, 18.22")

with st.form("parking_bbox_form"):
    col1, col2 = st.columns(2)

    with col1:
        min_lon = st.text_input(
            "Min Longitude",
            key="parking_min_lon",
            placeholder="-67.16"
        )
        max_lon = st.text_input(
            "Max Longitude",
            key="parking_max_lon",
            placeholder="-67.12"
        )

    with col2:
        min_lat = st.text_input(
            "Min Latitude",
            key="parking_min_lat",
            placeholder="18.19"
        )
        max_lat = st.text_input(
            "Max Latitude",
            key="parking_max_lat",
            placeholder="18.22"
        )

    apply_filter = st.form_submit_button("Apply Filter")

st.button("Clear Filter", on_click=clear_filter)

if apply_filter:
    try:
        st.session_state["parking_bbox"] = validate_bbox(
            [min_lon, min_lat, max_lon, max_lat]
        )
    except ValueError as error:
        st.error(str(error))
        st.stop()


# ==========================================
# RETRIEVE RECORDS FROM REST API
# ==========================================

try:
    with st.spinner("Loading parking areas from the API..."):
        parking_list = fetch_all_parking_areas(
            st.session_state["parking_bbox"]
        )

        parking_areas = []

        for record in parking_list:
            parking_id = record["parking_area_id"]
            detail = fetch_parking_details(parking_id)

            geometry = detail.get("geom")

            if isinstance(geometry, str):
                geometry = json.loads(geometry)

            if not isinstance(geometry, dict):
                raise ValueError(
                    f"Invalid geometry for parking area {parking_id}"
                )

            if geometry.get("type") not in ("Polygon", "MultiPolygon"):
                raise ValueError(
                    f"Invalid polygon type for parking area {parking_id}"
                )

            detail["geom"] = geometry
            parking_areas.append(detail)

except Exception as error:
    st.error(f"Unable to load parking areas: {error}")
    st.stop()


# ==========================================
# DISPLAY COUNT
# ==========================================

parking_ids = [
    area["parking_area_id"] for area in parking_areas
]

if len(parking_ids) != len(set(parking_ids)):
    st.error("Duplicate parking areas returned by the API.")
    st.stop()

st.write(f"Showing {len(parking_areas)} parking areas.")

if not parking_areas:
    st.info("No parking areas found for this filter.")
    st.stop()


# ==========================================
# PREPARE GEOMETRIES
# ==========================================

all_points = []

for area in parking_areas:
    all_points.extend(polygon_points(area["geom"]))

if not all_points:
    st.error("The API returned no polygon coordinates.")
    st.stop()

center_lat = sum(p[0] for p in all_points) / len(all_points)
center_lon = sum(p[1] for p in all_points) / len(all_points)


# ==========================================
# INTERACTIVE FOLIUM MAP
# ==========================================

parking_map = folium.Map(
    location=[center_lat, center_lon],
    zoom_start=12,
    tiles="OpenStreetMap"
)

for area in parking_areas:
    parking_id = escape(str(area["parking_area_id"]))
    capacity = escape(str(area.get("capacity")))

    popup_html = f"""
    <div style="min-width: 180px;">
        <b>Parking Area ID:</b> {parking_id}<br>
        <b>Capacity:</b> {capacity}
    </div>
    """

    folium.GeoJson(
        area["geom"],
        name=f"Parking Area {parking_id}",
        style_function=lambda feature: {
            "color": "blue",
            "weight": 2,
            "fillColor": "blue",
            "fillOpacity": 0.3
        },
        popup=folium.Popup(popup_html, max_width=250),
        tooltip=f"Parking Area {parking_id}"
    ).add_to(parking_map)

parking_map.fit_bounds(all_points)

st_folium(
    parking_map,
    height=550,
    width=None,
    returned_objects=[]
)


# ==========================================
# TABLE - SAME RECORDS AS MAP
# ==========================================

st.subheader("Parking Areas Table")

table_rows = []

for area in parking_areas:
    table_rows.append({
        "Parking Area ID": area["parking_area_id"],
        "Name": area.get("name"),
        "Capacity": area.get("capacity")
    })

st.dataframe(
    table_rows,
    use_container_width=True,
    hide_index=True
)
