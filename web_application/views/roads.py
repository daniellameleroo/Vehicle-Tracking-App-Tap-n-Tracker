import folium
import requests
import streamlit as st
from streamlit_folium import st_folium

import api_client


PAGE_SIZE = 1000
BBOX_KEYS = ["min_lon", "min_lat", "max_lon", "max_lat"]


@st.cache_data(ttl=300, show_spinner="Loading road segments...")
def load_all_roads():
    status, data = api_client.get("/road-segments/geojson")
    if status != 200:
        raise ValueError(data.get("detail", "Could not load road segments."))
    return data["features"]


@st.cache_data(ttl=300, show_spinner="Applying filter...")
def load_road_ids(bbox):
    road_ids = set()
    offset = 0

    while True:
        status, data = api_client.get("/road-segments", {
            "bbox": ",".join(str(value) for value in bbox),
            "limit": PAGE_SIZE,
            "offset": offset
        })
        if status != 200:
            raise ValueError(data.get("detail", "Could not filter road segments."))

        road_ids.update(road["road_id"] for road in data["items"])
        offset += PAGE_SIZE

        if offset >= data["count"]:
            return road_ids


def show_map(roads, bbox, selected_road):
    road_map = folium.Map(location=[18.22, -67.14], zoom_start=13)
    popup_fields = ["name", "speed_limit_kph"]
    popup_aliases = ["Street Name", "Speed Limit (km/h)"]

    layer = folium.GeoJson(
        {"type": "FeatureCollection", "features": roads},
        style_function=lambda road: {"color": "#1f77b4", "weight": 4},
        highlight_function=lambda road: {"color": "#d62728", "weight": 7},
        popup=folium.GeoJsonPopup(fields=popup_fields, aliases=popup_aliases)
    )
    layer.add_to(road_map)
    bounds = None

    if bbox:
        min_lon, min_lat, max_lon, max_lat = bbox
        bounds = [[min_lat, min_lon], [max_lat, max_lon]]
        folium.Rectangle(bounds, color="#d62728", weight=2, fill=False).add_to(road_map)

    if selected_road:
        selected_layer = folium.GeoJson(
            selected_road,
            style_function=lambda road: {"color": "#d62728", "weight": 8},
            popup=folium.GeoJsonPopup(fields=popup_fields, aliases=popup_aliases)
        )
        selected_layer.add_to(road_map)
        bounds = selected_layer.get_bounds()

    if bounds:
        road_map.fit_bounds(bounds, max_zoom=17)
    st_folium(road_map, height=550, use_container_width=True, returned_objects=[])


def clear_filter():
    st.session_state.pop("roads_bbox", None)
    for key in BBOX_KEYS:
        st.session_state[key] = None


st.title("Road Segments Map")
st.write("Select a road on the map or in the table to view its street name and speed limit.")

with st.form("roads_bbox_form"):
    st.subheader("Bounding Box Filter")
    st.caption("Example for Mayagüez: -67.16, 18.19, -67.12, 18.22")
    min_row = st.columns(2)
    min_lon = min_row[0].number_input("Min Longitude", -180.0, 180.0, None, 0.01, format="%.4f", key="min_lon", placeholder="e.g. -67.16")
    min_lat = min_row[1].number_input("Min Latitude", -90.0, 90.0, None, 0.01, format="%.4f", key="min_lat", placeholder="e.g. 18.19")
    max_row = st.columns(2)
    max_lon = max_row[0].number_input("Max Longitude", -180.0, 180.0, None, 0.01, format="%.4f", key="max_lon", placeholder="e.g. -67.12")
    max_lat = max_row[1].number_input("Max Latitude", -90.0, 90.0, None, 0.01, format="%.4f", key="max_lat", placeholder="e.g. 18.22")
    buttons = st.columns([1, 1, 4])
    apply_filter = buttons[0].form_submit_button("Apply Filter", type="primary")
    buttons[1].form_submit_button("Clear Filter", on_click=clear_filter)

if apply_filter:
    if None in (min_lon, min_lat, max_lon, max_lat):
        st.error("Fill in all four coordinates.")
    elif min_lon >= max_lon or min_lat >= max_lat:
        st.error("Minimum values must be less than maximum values.")
    else:
        st.session_state["roads_bbox"] = (min_lon, min_lat, max_lon, max_lat)

bbox = st.session_state.get("roads_bbox")

try:
    roads = load_all_roads()
    if bbox:
        road_ids = load_road_ids(bbox)
        roads = [road for road in roads if road["properties"]["road_id"] in road_ids]
except (requests.RequestException, ValueError) as error:
    st.error(f"Could not load road segments: {error}")
    st.stop()

if not roads:
    st.warning("No road segments found in this area.")
    st.stop()

table_key = f"roads_table_{bbox}"
selection = st.session_state.get(table_key)
selected_rows = selection.selection.rows if selection else []
selected_road = roads[selected_rows[0]] if selected_rows else None

st.write(f"Showing **{len(roads)}** road segments.")
show_map(roads, bbox, selected_road)

st.subheader("Road segments on the map")
st.caption("Click a row to zoom to that road on the map.")
st.dataframe(
    [
        {
            "Road ID": road["properties"]["road_id"],
            "Street Name": road["properties"]["name"],
            "Speed Limit (km/h)": road["properties"]["speed_limit_kph"]
        }
        for road in roads
    ],
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
    key=table_key
)
