import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import folium
from streamlit_folium import st_folium
import os
import json
from dotenv import load_dotenv
from collections import defaultdict

# --- Page Configuration ---
st.set_page_config(
    page_title="FloatChat AI PoC",
    page_icon="🌊",
    layout="wide"
)

# --- API Configuration ---
API_URL = "http://127.0.0.1:8000/query"
CESIUM_TOKEN = os.getenv("CESIUM_ION_TOKEN")

# --- Helper Functions ---
@st.cache_data
def generate_cesium_html(data):
    """Generates a Cesium HTML file from float data."""
    if not CESIUM_TOKEN:
        return "<p style='color: white; text-align: center;'>Cesium Ion Token not found.</p>"

    trajectories = defaultdict(list)
    for profile in data:
        trajectories[profile['platform_id']].append({'lat': profile['lat'], 'lon': profile['lon'], 'juld': profile.get('juld', 0)})
    
    for pid in trajectories:
        trajectories[pid].sort(key=lambda x: x['juld'])

    try:
        with open("templates/cesium_template.html", "r") as f:
            template = f.read()
    except FileNotFoundError:
        return "<p style='color: white; text-align: center;'>Error: `templates/cesium_template.html` not found.</p>"

    html_content = template.replace("{{ CESIUM_TOKEN }}", CESIUM_TOKEN)
    html_content = html_content.replace("'{{ FLOAT_DATA_JSON }}'", json.dumps(trajectories))
    
    return html_content

def get_filter_description(filters):
    """Creates a human-readable string from the active filters."""
    if not filters:
        return "Showing all available data."
    
    descriptions = []
    if 'lat_range' in filters:
        descriptions.append(f"a specific region (Lat: {filters['lat_range'][0]}° to {filters['lat_range'][1]}°)")
    if 'juld_range' in filters:
        descriptions.append("a specific time period")
    
    return "Displaying results for: " + " and ".join(descriptions)

# --- Main App UI ---
st.title("🌊 FloatChat AI: Indian ARGO Data Explorer")
st.caption("An enhanced PoC for conversational ocean data access")

# Initialize session state
if 'messages' not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "How can I help you explore the ARGO float data?"}]
if 'latest_data' not in st.session_state:
    st.session_state.latest_data = []
if 'latest_filters' not in st.session_state:
    st.session_state.latest_filters = {}


# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# User input
if prompt := st.chat_input("e.g., Show me floats in the Arabian Sea from the last 30 days"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing..."):
            try:
                response = requests.post(API_URL, json={"text": prompt})
                response.raise_for_status()
                result = response.json()
                
                summary = result.get("summary", "No summary available.")
                data = result.get("data", [])
                filters = result.get("filters", {})
                
                st.markdown(summary)
                st.session_state.latest_data = data
                st.session_state.latest_filters = filters
            
            except requests.exceptions.RequestException as e:
                summary = f"**Error:** Could not connect to the backend API. Please ensure the FastAPI server is running."
                st.error(summary)
                data = []
                filters = {}

    st.session_state.messages.append({"role": "assistant", "content": summary})

# --- Visualization Dashboard ---
if st.session_state.latest_data:
    st.markdown("---")
    st.header("📊 Data Visualization Dashboard")
    
    # ENHANCEMENT: Display the active filters to the user.
    st.info(get_filter_description(st.session_state.latest_filters))
    
    try:
        df = pd.DataFrame(st.session_state.latest_data)
        
        # Prepare flattened data for plotting
        profile_data = []
        for _, row in df.iterrows():
            if not all(k in row and row[k] for k in ['pres', 'temp', 'psal']):
                continue
            min_len = min(len(row['pres']), len(row['temp']), len(row['psal']))
            for i in range(min_len):
                profile_data.append({
                    'platform_id': row['platform_id'],
                    'pressure': row['pres'][i],
                    'temperature': row['temp'][i],
                    'salinity': row['psal'][i]
                })
        
        if profile_data:
            profile_df = pd.DataFrame(profile_data)
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("🌡️ Temperature Profile")
                fig_temp = px.scatter(
                    profile_df, x='temperature', y='pressure', color='platform_id',
                    title="Temperature vs. Pressure (Depth)",
                    labels={'pressure': 'Pressure (dbar)', 'temperature': 'Temperature (°C)'}
                )
                fig_temp.update_yaxes(autorange="reversed")
                st.plotly_chart(fig_temp, use_container_width=True)

            with col2:
                # ENHANCEMENT: Added a second plot for Salinity.
                st.subheader("💧 Salinity Profile")
                fig_psal = px.scatter(
                    profile_df, x='salinity', y='pressure', color='platform_id',
                    title="Salinity vs. Pressure (Depth)",
                    labels={'pressure': 'Pressure (dbar)', 'salinity': 'Salinity (PSU)'}
                )
                fig_psal.update_yaxes(autorange="reversed")
                st.plotly_chart(fig_psal, use_container_width=True)

        st.subheader("📍 Float Locations & Trajectories")
        # Combined Map and Globe view
        map_col, globe_col = st.columns(2)
        with map_col:
            if not df.empty:
                map_center = [df['lat'].mean(), df['lon'].mean()]
                m = folium.Map(location=map_center, zoom_start=4)
                for _, row in df.iterrows():
                    folium.Marker(
                        [row['lat'], row['lon']], 
                        popup=f"Float: {row['platform_id']}<br>Cycle: {row['cycle_number']}"
                    ).add_to(m)
                st_folium(m, width=700, height=500, returned_objects=[])
            else:
                st.warning("No location data available for map.")
        
        with globe_col:
             st.components.v1.html(generate_cesium_html(st.session_state.latest_data), height=500, scrolling=False)

        # ENHANCEMENT: Add an expandable section to view the raw data.
        with st.expander("View Raw Profile Data"):
            st.dataframe(df)

    except Exception as e:
        st.error(f"An error occurred while rendering the dashboard: {e}")

