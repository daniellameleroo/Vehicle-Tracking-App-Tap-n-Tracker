import streamlit as st

import api_client


def show_auth_page():
    st.title("Car Tracking")
    st.write("Log in or create an account to continue.")

    login_tab, signup_tab = st.tabs(["Log in", "Sign up"])

    with login_tab:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in")

        if submitted:
            if not username or not password:
                st.error("Enter your username and password.")
            else:
                status, data = api_client.login(username, password)
                if status == 200:
                    st.session_state["user"] = data
                    st.rerun()
                else:
                    st.error(data.get("detail", "Login failed."))

    with signup_tab:
        with st.form("signup_form"):
            new_username = st.text_input("Username", key="signup_username")
            new_password = st.text_input("Password (at least 6 characters)", type="password", key="signup_password")
            created = st.form_submit_button("Create account")

        if created:
            if not new_username or len(new_password) < 6:
                st.error("Username is required and the password needs at least 6 characters.")
            else:
                status, data = api_client.signup(new_username, new_password)
                if status == 201:
                    st.session_state["user"] = data
                    st.session_state["welcome"] = f"Account created. Welcome, {data['username']}!"
                    st.rerun()
                else:
                    st.error(data.get("detail", "Sign up failed."))
