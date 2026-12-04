import streamlit as st
import pandas as pd
import requests

import api_client


@st.cache_data(ttl=300, show_spinner="Counting daily pings...")
def get_daily_pings():
    status, data = api_client.get("/location-pings/daily-count")
    if status != 200:
        raise ValueError(data.get("detail", "Could not get daily ping counts."))
    return data


st.title("Daily ping count")
st.space("small")

try:
    ping_counts = get_daily_pings()
except (requests.RequestException, ValueError) as error:
    st.error(f"Could not get daily ping counts: {error}")
    st.stop()

if not ping_counts:
    st.warning("No daily pings available to count.")
    st.stop()

df = pd.DataFrame(ping_counts)
st.bar_chart(df, x="day", y="count", x_label="Day", y_label="Number of Pings", color="#1f77b4")