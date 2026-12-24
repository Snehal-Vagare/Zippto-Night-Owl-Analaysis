from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

HERE = Path(__file__).parent
st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.title("Zippto Night Owl: is 00:00-04:00 delivery worth it?")


@st.cache_data
def load():
    data = pd.read_csv(HERE / "dashboard_orders.csv.gz", parse_dates=["date"])
    sizes = pd.read_csv(HERE / "group_sizes.csv").set_index("group")["users"]
    return data, sizes


df, sizes = load()

# ---------------- filters ----------------
st.sidebar.header("Filters")
all_cities = sorted(df["city"].unique())
all_bands = sorted(df["hour_band"].unique())
all_groups = sorted(df["group"].unique())
cities = st.sidebar.multiselect("City", all_cities, default=all_cities)
bands = st.sidebar.multiselect("Hour band", all_bands, default=all_bands)
weeks = st.sidebar.slider("Week (9 = launch week)", 1, 16, (9, 16))
groups = st.sidebar.multiselect("Experiment group", all_groups, default=all_groups)

f = df[
    df["city"].isin(cities)
    & df["hour_band"].isin(bands)
    & df["week_no"].between(weeks[0], weeks[1])
    & df["group"].isin(groups)
]
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()

# ---------------- headline numbers ----------------
n_orders = len(f)
gmv = f["gmv"].sum()
repeat = (f.groupby("customer_id").size() >= 2).mean() * 100

c = st.columns(7)
c[0].metric("Orders", f"{n_orders:,}")
c[1].metric("GMV", f"Rs {gmv / 1e7:,.2f} Cr")
c[2].metric("AOV", f"Rs {gmv / n_orders:,.0f}")
c[3].metric("Margin per order", f"Rs {f['margin'].mean():,.2f}")
c[4].metric("Repeat rate", f"{repeat:.1f}%")
c[5].metric("On-time", f"{f['on_time'].mean() * 100:.1f}%")
c[6].metric("Refund rate", f"{f['refund_amount'].sum() / gmv * 100:.2f}%")
st.caption("Margin = 22% of (GMV - discount) + delivery fee - rider cost - Rs 7 packaging - night store cost "
           "(Rs 2,300 per store per night, spread over that store-night's orders). "
           "Repeat rate = share of customers in this filter with 2 or more orders.")


def summary(d, by):
    g = d.groupby(by).agg(orders=("order_id", "size"), customers=("customer_id", "nunique"),
                          gmv=("gmv", "sum"), aov=("gmv", "mean"),
                          margin_per_order=("margin", "mean"), on_time=("on_time", "mean"))
    g["on_time_pct"] = g["on_time"] * 100
    return g.drop(columns="on_time").round(2).reset_index()


tab1, tab2, tab3 = st.tabs(["Trend and hour bands", "Experiment", "Drill-down"])

with tab1:
    weekly = summary(f, "week_no")
    a, b = st.columns(2)
    a.plotly_chart(px.line(weekly, x="week_no", y="orders", markers=True, title="Orders per week"))
    b.plotly_chart(px.line(weekly, x="week_no", y="margin_per_order", markers=True,
                           title="Margin per order (Rs) per week"))
    band = summary(f, "hour_band")
    a, b = st.columns(2)
    fig_m = px.bar(band, x="hour_band", y="margin_per_order", title="Margin per order (Rs) by hour band")
    fig_m.update_xaxes(type="category")
    fig_t = px.bar(band, x="hour_band", y="on_time_pct", title="On-time % by hour band")
    fig_t.update_xaxes(type="category")
    a.plotly_chart(fig_m)
    b.plotly_chart(fig_t)

with tab2:
    st.write("Night orders per assigned user, by week and experiment group "
             "(exact with all cities selected; the gap between the lines is what matters).")
    night = f[f["is_night"] & f["group"].isin(["control", "free_delivery"])]
    if night.empty:
        st.info("No night orders in this filter. Include the 00-04 band.")
    else:
        wk = night.groupby(["week_no", "group"]).size().rename("orders").reset_index()
        wk["per_user"] = wk["orders"] / wk["group"].map(sizes)
        st.plotly_chart(px.line(wk, x="week_no", y="per_user", color="group", markers=True,
            color_discrete_map={"control": "#2E6F9E", "free_delivery": "#C0504D"}))
        pv = wk.pivot(index="week_no", columns="group", values="per_user")
        if {"control", "free_delivery"} <= set(pv.columns):
            pv["lift_pct"] = (pv["free_delivery"] / pv["control"] - 1) * 100
        st.dataframe(pv.round(4))
        st.dataframe(summary(night, "group"))

with tab3:
    st.write("Click down: city, then store, then hour of day.")
    st.dataframe(summary(f, "city"))
    city = st.selectbox("Pick a city", sorted(f["city"].unique()))
    by_store = summary(f[f["city"] == city], "store_id")
    st.dataframe(by_store)
    store = st.selectbox("Pick a store", by_store["store_id"].tolist())
    by_hour = summary(f[(f["city"] == city) & (f["store_id"] == store)], "hour")
    fig_h = px.bar(by_hour, x="hour", y="orders", title=f"Orders by hour, store {store}")
    fig_h.update_xaxes(type="category")
    st.plotly_chart(fig_h)