from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Sahulat | Operations",
    page_icon=":material/space_dashboard:",
    layout="wide",
)

DATA_DIR = Path(__file__).resolve().parent
STATUS_LABELS = {
    "completed": "Completed",
    "pending": "Pending",
    "in progress": "In progress",
    "cancelled": "Cancelled",
    "no-show": "No-show",
}
COLORS = ["#087E75", "#58A99B", "#F2B66D", "#E37C68", "#7386A8", "#A7B8A8"]


def polish_chart(chart, **layout):
    style = {
        "template": "plotly_white",
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": dict(family="Arial, sans-serif", color="#42514D", size=12),
        "margin": dict(l=10, r=12, t=10, b=10),
    }
    style.update(layout)
    chart.update_layout(**style)
    chart.update_xaxes(showgrid=False, zeroline=False)
    chart.update_yaxes(showgrid=False, zeroline=False)
    return chart


def find_csv(*names):
    for name in names:
        path = DATA_DIR / name
        if path.exists():
            return path
    raise FileNotFoundError(f"Could not find any of: {', '.join(names)}")


@st.cache_data
def load_data():
    bookings = pd.read_csv(find_csv("bookings_cleaned.csv"))
    customers = pd.read_csv(find_csv("customers_cleaned.csv", "customers_cleaned (1).csv"))
    payments = pd.read_csv(find_csv("payments_cleaned.csv"))

    for frame, column in (
        (bookings, "booked_at"),
        (bookings, "scheduled_for"),
        (customers, "signup_date"),
        (payments, "paid_at"),
    ):
        frame[column] = pd.to_datetime(frame[column], errors="coerce")

    bookings["status"] = (
        bookings["status"].astype("string").str.strip().str.lower().map(STATUS_LABELS).fillna("Other")
    )
    bookings["area"] = bookings["area"].astype("string").str.strip()
    return bookings, customers, payments


try:
    bookings, customers, payments = load_data()
except (FileNotFoundError, pd.errors.ParserError) as exc:
    st.error(f"Could not load the cleaned CSV files: {exc}", icon=":material/error:")
    st.stop()

st.title("Sahulat operations", icon=":material/space_dashboard:")
st.caption("A clear view of bookings, customers and payments across Karachi.")

with st.sidebar:
    st.header("Filters", icon=":material/filter_list:")
    areas = sorted(bookings["area"].dropna().unique().tolist())
    statuses = sorted(bookings["status"].dropna().unique().tolist())
    channels = sorted(bookings["channel"].dropna().unique().tolist())
    chosen_areas = st.multiselect("Area", areas, default=areas)
    chosen_statuses = st.multiselect("Booking status", statuses, default=statuses)
    chosen_channels = st.multiselect("Booking channel", channels, default=channels)

    valid_dates = bookings["booked_at"].dropna()
    if valid_dates.empty:
        st.error("No valid booking dates were found in bookings_cleaned.csv.")
        st.stop()

    min_date, max_date = valid_dates.min().date(), valid_dates.max().date()
    date_range = st.date_input(
        "Booking date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    st.caption("Filters apply to the overview and booking related payments.")

if isinstance(date_range, (tuple, list)):
    start_date = date_range[0] if len(date_range) > 0 else None
    end_date = date_range[1] if len(date_range) > 1 else None
else:
    start_date = end_date = date_range

filtered = bookings[
    bookings["area"].isin(chosen_areas)
    & bookings["status"].isin(chosen_statuses)
    & bookings["channel"].isin(chosen_channels)
].copy()
if start_date is not None:
    filtered = filtered[filtered["booked_at"].dt.date >= start_date]
if end_date is not None:
    filtered = filtered[filtered["booked_at"].dt.date <= end_date]

filtered_ids = filtered["booking_id"]
filtered_payments = payments[payments["booking_id"].isin(filtered_ids)].copy()
filtered_customers = customers[customers["customer_id"].isin(filtered["customer_id"].unique())].copy()

if filtered.empty:
    st.warning("No bookings match these filters. Try a wider date range or different selections.", icon=":material/info:")
    st.stop()

completed_count = int(filtered["status"].eq("Completed").sum())
completion_rate = completed_count / len(filtered) * 100
total_paid = int(filtered_payments["amount_pkr"].sum())
average_quote = filtered["quoted_price_pkr"].mean()

with st.container(horizontal=True):
    st.metric("Bookings", f"{len(filtered):,}", border=True)
    st.metric("Completion rate", f"{completion_rate:.1f}%", border=True)
    st.metric("Payments collected", f"PKR {total_paid:,.0f}", border=True)
    st.metric("Average quoted price", f"PKR {average_quote:,.0f}", border=True)

overview, booking_tab, customer_tab, payment_tab = st.tabs(
    ["Overview", "Bookings", "Customers", "Payments"],
    default="Overview",
)

with overview:
    st.subheader("Booking activity")
    if start_date is not None and end_date is not None:
        period_label = f"{start_date:%b %d, %Y} – {end_date:%b %d, %Y}"
    elif start_date is not None:
        period_label = f"From {start_date:%b %d, %Y}"
    elif end_date is not None:
        period_label = f"Through {end_date:%b %d, %Y}"
    else:
        period_label = "All booking dates"
    st.caption(period_label)

    monthly = filtered.dropna(subset=["booked_at"]).copy()
    monthly["month"] = monthly["booked_at"].dt.to_period("M").dt.to_timestamp()
    monthly_counts = monthly.groupby("month", as_index=False).size().rename(columns={"size": "Bookings"})

    status_counts = filtered["status"].value_counts().rename_axis("Status").reset_index(name="Bookings")
    chart_col, status_col = st.columns([1.55, 1])
    with chart_col:
        with st.container(border=True):
            st.markdown("**Monthly bookings**")
            if monthly_counts.empty:
                st.info("No dated bookings in this selection.")
            else:
                trend = px.area(
                    monthly_counts,
                    x="month",
                    y="Bookings",
                    markers=True,
                    color_discrete_sequence=[COLORS[0]],
                )
                polish_chart(
                    trend,
                    margin=dict(l=4, r=8, t=8, b=4),
                    xaxis_title=None,
                    yaxis_title="Bookings",
                    hovermode="x unified",
                )
                trend.update_traces(line=dict(width=3), fill="tozeroy", fillcolor="rgba(8,126,117,0.12)")
                st.plotly_chart(trend, width="stretch", config={"displayModeBar": False}, alt="Monthly booking volume over the selected date range")
    with status_col:
        with st.container(border=True):
            st.markdown("**Booking status**")
            status_chart = px.pie(
                status_counts,
                names="Status",
                values="Bookings",
                hole=0.66,
                color_discrete_sequence=COLORS,
            )
            polish_chart(
                status_chart,
                margin=dict(l=4, r=4, t=8, b=4),
                legend_title=None,
            )
            status_chart.update_traces(textposition="inside", textinfo="percent")
            st.plotly_chart(status_chart, width="stretch", config={"displayModeBar": False}, alt="Share of bookings by status")

    lower_left, lower_middle, lower_right = st.columns([1, 1, 1])
    with lower_left:
        with st.container(border=True):
            st.markdown("**Busiest areas**")
            area_counts = filtered["area"].value_counts().head(8).rename_axis("Area").reset_index(name="Bookings")
            area_chart = px.bar(
                area_counts.sort_values("Bookings"),
                x="Bookings",
                y="Area",
                orientation="h",
                color_discrete_sequence=[COLORS[0]],
            )
            polish_chart(
                area_chart,
                margin=dict(l=6, r=8, t=8, b=8),
                xaxis_title=None,
                yaxis_title=None,
                showlegend=False,
            )
            st.plotly_chart(area_chart, width="stretch", config={"displayModeBar": False}, alt="Eight areas with the most bookings")
    with lower_middle:
        with st.container(border=True):
            st.markdown("**Monthly payments**")
            paid = filtered_payments.dropna(subset=["paid_at"]).copy()
            if paid.empty:
                st.info("No dated payments are linked to these bookings.")
            else:
                paid["month"] = paid["paid_at"].dt.to_period("M").dt.to_timestamp()
                monthly_paid = paid.groupby("month", as_index=False)["amount_pkr"].sum()
                payment_trend = px.line(
                    monthly_paid,
                    x="month",
                    y="amount_pkr",
                    markers=True,
                    color_discrete_sequence=[COLORS[1]],
                )
                polish_chart(
                    payment_trend,
                    margin=dict(l=4, r=8, t=8, b=8),
                    xaxis_title=None,
                    yaxis_title="PKR collected",
                    hovermode="x unified",
                )
                payment_trend.update_yaxes(tickformat=",.0f")
                st.plotly_chart(payment_trend, width="stretch", config={"displayModeBar": False}, alt="Monthly payments collected for the selected bookings")
    with lower_right:
        with st.container(border=True):
            st.markdown("**Payments by method**")
            if filtered_payments.empty:
                st.info("No payments are linked to the selected bookings.")
            else:
                method_totals = filtered_payments.groupby("method", as_index=False)["amount_pkr"].sum().sort_values("amount_pkr", ascending=True)
                method_chart = px.bar(
                    method_totals,
                    x="amount_pkr",
                    y="method",
                    orientation="h",
                    color_discrete_sequence=[COLORS[1]],
                )
                polish_chart(
                    method_chart,
                    margin=dict(l=4, r=8, t=8, b=8),
                    xaxis_title="Amount (PKR)",
                    yaxis_title=None,
                    showlegend=False,
                )
                method_chart.update_xaxes(tickformat=",.0f")
                st.plotly_chart(method_chart, width="stretch", config={"displayModeBar": False}, alt="Payment amount collected by payment method")

    with st.container(border=True):
        st.markdown("**Latest bookings**")
        recent = filtered.sort_values("booked_at", ascending=False).head(8)
        st.dataframe(
            recent[["booking_id", "booked_at", "area", "status", "quoted_price_pkr", "channel"]],
            column_config={
                "booking_id": st.column_config.TextColumn("Booking ID"),
                "booked_at": st.column_config.DatetimeColumn("Booked at", format="MMM D, YYYY · h:mm a"),
                "area": st.column_config.TextColumn("Area"),
                "status": st.column_config.TextColumn("Status"),
                "quoted_price_pkr": st.column_config.NumberColumn("Quoted price", format="PKR %,.0f"),
                "channel": st.column_config.TextColumn("Channel"),
            },
            hide_index=True,
            alt="Eight most recent bookings matching the selected filters",
        )

with booking_tab:
    st.subheader("Bookings")
    st.caption(f"Showing {len(filtered):,} bookings for the current filters.")
    st.download_button(
        "Download bookings CSV",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="sahulat_bookings.csv",
        mime="text/csv",
        icon=":material/download:",
    )
    st.dataframe(filtered, hide_index=True, width="stretch", alt="Bookings matching the selected filters")

with customer_tab:
    st.subheader("Customers")
    st.caption(f"{len(filtered_customers):,} customers linked to the filtered bookings.")
    st.download_button(
        "Download customers CSV",
        data=filtered_customers.to_csv(index=False).encode("utf-8"),
        file_name="sahulat_customers.csv",
        mime="text/csv",
        icon=":material/download:",
    )
    st.dataframe(filtered_customers, hide_index=True, width="stretch", alt="Customers linked to the selected bookings")

with payment_tab:
    st.subheader("Payments")
    st.caption(f"{len(filtered_payments):,} payments linked to the filtered bookings · PKR {total_paid:,.0f} collected.")
    st.download_button(
        "Download payments CSV",
        data=filtered_payments.to_csv(index=False).encode("utf-8"),
        file_name="sahulat_payments.csv",
        mime="text/csv",
        icon=":material/download:",
    )
    st.dataframe(filtered_payments, hide_index=True, width="stretch", alt="Payments linked to the selected bookings")
