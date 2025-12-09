import os
import json
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000")

st.set_page_config(page_title="Holiday Hosting Meal Helper", page_icon="🎄", layout="wide")
st.title("Holiday Hosting Meal Helper 🎄")

with st.sidebar:
    st.header("API")
    st.write(API_BASE)
    st.divider()
    st.markdown("Fill the form and click **Generate Plan**.")

col1, col2 = st.columns(2)

with col1:
    headcount = st.number_input("Headcount", min_value=1, max_value=50, value=8)
    dietary = st.multiselect("Dietary filters (leave empty for none)", [
        "vegetarian", "vegan", "gluten free", "ketogenic", "paleo",
        "primal", "whole 30", "pescetarian", "lacto-vegetarian", "ovo-vegetarian"
    ])
    cuisines_to_avoid = st.text_input("Cuisines to avoid (comma-separated)", "indian")
    include_dishes = st.text_input("Must-include dishes (comma-separated)", "Butter Chicken")
    include_cuisines = st.text_input("Must-include cuisines (comma-separated)", "thai")
    budget = st.selectbox("Budget", ["low", "medium", "high"], index=1)
    timebox = st.number_input("Timebox minutes (0 = none)", min_value=0, max_value=600, value=120)
with col2:
    event_time = st.text_input("Event time ISO (e.g., 2025-12-09T18:00:00)", "2025-12-09T18:00:00")
    tone = st.selectbox("Tone", ["holiday", "formal", "casual", "summer-bbq", "brand"], index=0)
    notes = st.text_area("Notes (optional)", "Family dinner, kids attending.")
    location = st.text_input("Location (optional, city/zip)", "")

if st.button("Generate Plan", type="primary"):
    payload = {
        "headcount": headcount,
        "dietary": dietary,
        "cuisines_to_avoid": [c.strip() for c in cuisines_to_avoid.split(",") if c.strip()],
        "include_dishes": [c.strip() for c in include_dishes.split(",") if c.strip()],
        "include_cuisines": [c.strip() for c in include_cuisines.split(",") if c.strip()],
        "budget": budget,
        "timebox_minutes": timebox if timebox > 0 else None,
        "event_time_iso": event_time or None,
        "tone": tone,
        "notes": notes or None,
        "location": location or None,
    }
    try:
        resp = requests.post(f"{API_BASE}/api/plan", json=payload, timeout=60)
        if resp.status_code == 200:
            data = resp.json()
            st.success("Plan generated")

            st.subheader("Menu")
            for item in data.get("menu", []):
                st.markdown(f"**{item.get('course','').title()}** — {item.get('title','')}")
                if item.get("diet"):
                    st.caption("Diet: " + ", ".join(item["diet"]))
                if item.get("ingredients"):
                    st.caption("Ingredients: " + "; ".join(item["ingredients"]))
                st.write(item.get("why",""))
                st.divider()

            st.subheader("Shopping List")
            st.json(data.get("shopping", []))

            st.subheader("Timeline")
            st.json(data.get("timeline", []))

            st.subheader("Setup Tips")
            st.json(data.get("setup", []))

            st.subheader("Notes")
            st.write(data.get("notes", ""))

            with st.expander("Raw JSON"):
                st.code(json.dumps(data, indent=2), language="json")
        else:
            st.error(f"Error {resp.status_code}: {resp.text}")
    except Exception as e:
        st.error(f"Request failed: {e}")