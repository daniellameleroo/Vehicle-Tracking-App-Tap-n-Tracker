from datetime import date, datetime, time

import folium
import requests
import streamlit as st
from streamlit_folium import st_folium

import api_client

TRIP_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b", "#e377c2"]



@st.cache_data(ttl=300, show_spinner="Loading vehicle...")
def load_vehicles():
    status, data = api_client.get("/vehicles", {"limit": 1000})
    if status != 200:
        raise ValueError(data.get("detail", "Could not load vehicles"))
    return data["items"]


@st.cache_data(ttl=300)

def load_breadcrumb(vehicle_id, start_ts, end_ts):
    status, data = api_client.get(f"/vehicles/{vehicle_id}/breadcrumb", {
        "start_ts": start_ts.isoformat() + "Z",
        "end_ts": end_ts.isoformat() + "Z"
    })
    if status != 200:
        raise ValueError(data.get("detail", "Could not load breadcrumbs."))
    return data


def to_lat_lon(ping):
    lon, lat = ping["geometry"]["coordinates"]
    return [lat, lon]


def show_map(pings, selected_trip):
    road_map = folium.Map(location=[18.22, -67.14], zoom_start=13)
    trip_ids = list(dict.fromkeys(ping["trip_id"] for ping in pings))
    trip_colors = {trip_id: TRIP_COLORS[index % len(TRIP_COLORS)] for index, trip_id in enumerate(trip_ids)}
    shown_trips = [selected_trip] if selected_trip is not None else trip_ids

    for trip_id in shown_trips:
        trip_pings = [ping for ping in pings if ping["trip_id"] == trip_id]
        points = [to_lat_lon(ping) for ping in trip_pings]
        label = f"Trip {trip_id}" if trip_id is not None else "No trip"
        folium.PolyLine(points, color=trip_colors[trip_id], weight=5, tooltip=label).add_to(road_map)

        for ping in trip_pings:
            folium.CircleMarker(
                to_lat_lon(ping),
                radius=3,
                color=trip_colors[trip_id],
                fill=True,
                fill_opacity=1,
                popup=f"Ping {ping['ping_id']}<br>{ping['ts']}<br>Trip {ping['trip_id']}<br>{ping['speed_kph']} km/h"
            ).add_to(road_map)

        folium.Marker(points[0], tooltip=f"{label} start", icon=folium.Icon(color="green", icon="play")).add_to(road_map)
        folium.Marker(points[-1], tooltip=f"{label} end", icon=folium.Icon(color="red", icon="stop")).add_to(road_map)

    shown_points = [to_lat_lon(ping) for ping in pings if ping["trip_id"] in shown_trips]
    road_map.fit_bounds(shown_points, max_zoom=17)
    st_folium(road_map, height=550, use_container_width=True, returned_objects=[])


DEFAULT_FORM = {
    "breadcrumb_start_date": date(2025, 11, 4),
    "breadcrumb_start_time": time(13, 0),
    "breadcrumb_end_date": date(2025, 11, 4),
    "breadcrumb_end_time": time(15, 0)
}


def clear_search():
    st.session_state.pop("breadcrumb_vehicle_id", None)
    st.session_state.pop("breadcrumb_vehicle", None)
    for key, value in DEFAULT_FORM.items():
        st.session_state[key] = value


for key, value in DEFAULT_FORM.items():
    st.session_state.setdefault(key, value)


st.title("Vehicle Breadcrumbs")
st.write("Choose a vehicle and a time range to see the path it followed and its trip ID.")

try:
    vehicles = load_vehicles()
except (requests.exceptions.RequestException, ValueError) as error:
    st.error(f"Could not load vehicles: {error}")
    st.stop()

vehicle_labels = {
    vehicle["vehicle_id"]: f"{vehicle['vehicle_id']} - {vehicle['plate_number']} ({vehicle['make']} {vehicle['model']})"
    for vehicle in vehicles
}

with st.form("breadcrumb_form"):
    vehicle_id = st.selectbox("Vehicle", list(vehicle_labels), format_func=vehicle_labels.get, key="breadcrumb_vehicle")
    start_row = st.columns(2)
    start_date = start_row[0].date_input("Start date", key="breadcrumb_start_date")
    start_time = start_row[1].time_input("Start time (UTC)", step=60, key="breadcrumb_start_time")
    end_row = st.columns(2)
    end_date = end_row[0].date_input("End date", key="breadcrumb_end_date")
    end_time = end_row[1].time_input("End time (UTC)", step=60, key="breadcrumb_end_time")
    buttons = st.columns([2, 1, 3])
    show_trail = buttons[0].form_submit_button("Show breadcrumb", type="primary")
    buttons[1].form_submit_button("Clear", on_click=clear_search)

if show_trail:
    start_ts = datetime.combine(start_date, start_time)
    end_ts = datetime.combine(end_date, end_time)
    if start_ts >= end_ts:
        st.error("Start time must be before end time.")
    else:
        st.session_state["breadcrumb_vehicle_id"] = (vehicle_id, start_ts, end_ts)


query = st.session_state.get("breadcrumb_vehicle_id")
if not query:
    st.info("Select a vehicle and time range to see its breadcrumb.")
    st.stop()

vehicle_id, start_ts, end_ts = query

try:
    pings = load_breadcrumb(vehicle_id, start_ts, end_ts)
except (requests.exceptions.RequestException, ValueError) as error:
    st.error(f"Could not load breadcrumb: {error}")
    st.stop()

if not pings:
    st.warning("This vehicle has no pings in that time range.")
    st.stop()


trip_ids = list(dict.fromkeys(ping["trip_id"] for ping in pings))
trip_text = ", ".join(str(trip_id) if trip_id is not None else "none" for trip_id in trip_ids)

trips_table_key = f"breadcrumb_trips_{query}"
selection = st.session_state.get(trips_table_key)
selected_rows = selection.selection.rows if selection else []
selected_trip = trip_ids[selected_rows[0]] if selected_rows else None

summary = st.columns(3)
summary[0].metric("Vehicle", vehicle_id)
summary[1].metric("Trip ID" if len(trip_ids) == 1 else "Trip IDs", trip_text)
summary[2].metric("Pings", len(pings))

show_map(pings, selected_trip)

st.subheader("Trips")
st.caption("Click a trip to see only that route on the map. Click it again to see all trips.")
st.dataframe(
    [
        {
            "Trip ID": trip_id,
            "Start (UTC)": next(ping["ts"] for ping in pings if ping["trip_id"] == trip_id),
            "End (UTC)": [ping["ts"] for ping in pings if ping["trip_id"] == trip_id][-1],
            "Pings": sum(1 for ping in pings if ping["trip_id"] == trip_id)
        }
        for trip_id in trip_ids
    ],
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
    key=trips_table_key
)

st.subheader("Pings in the breadcrumb")
st.dataframe(
    [
        {
            "Ping ID": ping["ping_id"],
            "Time (UTC)": ping["ts"],
            "Trip ID": ping["trip_id"],
            "Speed (km/h)": ping["speed_kph"],
            "Heading (deg)": ping["heading_deg"],
            "Latitude": ping["geometry"]["coordinates"][1],
            "Longitude": ping["geometry"]["coordinates"][0]
        }
        for ping in pings
        if selected_trip is None or ping["trip_id"] == selected_trip
    ],
    hide_index=True
)