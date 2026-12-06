import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="Sahulat Dashboard", page_icon="🏠", layout="wide")

# ---------- load data (with error handling) ----------
@st.cache_data
def load_data():
    bookings = pd.read_csv("bookings_cleaned.csv")
    customers = pd.read_csv("customers_cleaned.csv")
    payments = pd.read_csv("payments_cleaned.csv")
    bookings["booked_at"] = pd.to_datetime(bookings["booked_at"], errors="coerce")
    customers["signup_date"] = pd.to_datetime(customers["signup_date"], errors="coerce")
    payments["paid_at"] = pd.to_datetime(payments["paid_at"], errors="coerce")
    return bookings, customers, payments

try:
    bookings, customers, payments = load_data()
except FileNotFoundError:
    st.error("CSV files not found. Keep the three *_cleaned.csv files in the same folder as app.py")
    st.stop()

# ---------- header ----------
st.title("🏠 Sahulat Dashboard")
st.caption("Bookings, customers and payments (cleaned data)")

# ---------- sidebar filters ----------
st.sidebar.header("Filters")
areas = sorted(bookings["area"].dropna().unique())
statuses = sorted(bookings["status"].dropna().unique())

chosen_areas = st.sidebar.multiselect("Area", areas, default=areas)
chosen_status = st.sidebar.multiselect("Status", statuses, default=statuses)

min_d, max_d = bookings["booked_at"].min().date(), bookings["booked_at"].max().date()
date_range = st.sidebar.date_input("Booking date range", (min_d, max_d), min_value=min_d, max_value=max_d)

f = bookings[bookings["area"].isin(chosen_areas) & bookings["status"].isin(chosen_status)]
if len(date_range) == 2:
    f = f[(f["booked_at"].dt.date >= date_range[0]) & (f["booked_at"].dt.date <= date_range[1])]

if f.empty:
    st.warning("No bookings match these filters. Please change the filters.")
    st.stop()

f_pay = payments[payments["booking_id"].isin(f["booking_id"])]

# ---------- KPI cards ----------
k1, k2, k3, k4 = st.columns(4)
k1.metric("📅 Bookings", f"{len(f):,}")
k2.metric("👥 Customers", f"{len(customers):,}")
k3.metric("💰 Total payments (PKR)", f"{int(f_pay['amount_pkr'].sum()):,}")
k4.metric("🏷️ Avg quoted price (PKR)", f"{int(f['quoted_price_pkr'].mean()):,}")

st.divider()

# ---------- tabs ----------
tab1, tab2, tab3 = st.tabs(["📅 Bookings", "👥 Customers", "💳 Payments"])

with tab1:
    a, b = st.columns(2)
    area_counts = f["area"].value_counts().reset_index()
    area_counts.columns = ["area", "bookings"]
    a.plotly_chart(px.bar(area_counts, x="area", y="bookings", color="bookings",
                          title="Bookings per area"), use_container_width=True)

    status_counts = f["status"].value_counts().reset_index()
    status_counts.columns = ["status", "bookings"]
    b.plotly_chart(px.pie(status_counts, names="status", values="bookings", hole=0.4,
                          title="Bookings by status"), use_container_width=True)

