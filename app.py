import streamlit as st
from supabase import create_client

st.title("Lane Rate Tracker")

supabase = create_client(
    st.secrets["SUPABASE_URL"],
    st.secrets["SUPABASE_KEY"],
)

lanes = supabase.table("lanes").select("*").order("lane_id").execute().data
lane_labels = {
    lane["lane_id"]: f'{lane["origin_city"]} → {lane["destination_city"]}'
    for lane in lanes
}

st.subheader("Add a rate")

with st.form("add_rate"):
    lane_id = st.selectbox(
        "Lane",
        options=list(lane_labels.keys()),
        format_func=lambda x: lane_labels[x],
    )
    courier = st.text_input("Courier name")
    rate = st.number_input("Rate (INR)", min_value=0.0, step=10.0)
    weight = st.number_input("Weight (kg)", min_value=0.0, step=0.5)
    days = st.number_input("Delivery days", min_value=0, step=1)
    submitted = st.form_submit_button("Add rate")

    if submitted:
        if courier and rate > 0:
            supabase.table("rate_snapshots").insert({
                "lane_id": lane_id,
                "courier_name": courier.strip(),
                "rate_amount": rate,
                "currency": "INR",
                "weight_kg": weight,
                "delivery_days": int(days),
            }).execute()
            st.success("Rate added")
            st.rerun()
        else:
            st.error("Courier name and rate are required")

st.subheader("All rates")

rates = (
    supabase.table("rate_snapshots")
    .select("*")
    .order("fetched_at", desc=True)
    .execute()
    .data
)

for r in rates:
    r["lane"] = lane_labels.get(r["lane_id"], r["lane_id"])

filter_lane = st.selectbox(
    "Show rates for",
    options=["All lanes"] + list(lane_labels.values()),
)

shown = rates if filter_lane == "All lanes" else [
    r for r in rates if r["lane"] == filter_lane
]

if shown:
    cheapest = min(shown, key=lambda r: r["rate_amount"])
    st.metric(
        "Cheapest rate",
        f'₹{cheapest["rate_amount"]:,.0f}',
        f'{cheapest["courier_name"]} · {cheapest["lane"]}',
    )

display_rows = [
    {
        "Lane": r["lane"],
        "Courier": r["courier_name"],
        "Rate (INR)": r["rate_amount"],
        "Weight (kg)": r["weight_kg"],
        "Delivery days": r["delivery_days"],
        "Recorded at": r["fetched_at"][:16].replace("T", " "),
    }
    for r in shown
]

st.dataframe(display_rows, hide_index=True)

with st.expander("Add a new lane"):
    with st.form("add_lane"):
        origin = st.text_input("Origin city")
        destination = st.text_input("Destination city")
        distance = st.number_input("Distance (km)", min_value=0, step=1)
        if st.form_submit_button("Add lane"):
            if origin and destination:
                supabase.table("lanes").insert({
                    "origin_city": origin.strip(),
                    "destination_city": destination.strip(),
                    "distance_km": int(distance),
                }).execute()
                st.rerun()
