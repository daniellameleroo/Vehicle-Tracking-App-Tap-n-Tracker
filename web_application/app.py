import streamlit as st

from auth_page import show_auth_page


st.set_page_config(page_title="Car Tracking", layout="wide")

if "user" not in st.session_state:
    show_auth_page()
    st.stop()

if "welcome" in st.session_state:
    st.toast(st.session_state.pop("welcome"), icon=":material/check_circle:")

with st.sidebar:
    st.write(f"Logged in as **{st.session_state['user']['username']}**")
    if st.button("Log out"):
        del st.session_state["user"]
        st.rerun()

pages = st.navigation([
    st.Page("views/parking.py", title="Parking areas"),
    st.Page("views/roads.py", title="Road segments"),
    st.Page("views/latest_pings.py", title="Latest vehicle pings"),
    st.Page("views/breadcrumb.py", title="Vehicle breadcrumb"),
    st.Page("views/daily_pings.py", title="Daily ping count"),
])
pages.run()
