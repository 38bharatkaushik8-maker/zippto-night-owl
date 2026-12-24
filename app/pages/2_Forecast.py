"""Forecast page (bonus): next 4 weeks of night orders, and night users' day ordering."""
import altair as alt
import pandas as pd
import streamlit as st

from lib.data import BLUE, ROOT, style

st.set_page_config(page_title="Forecast | Zippto Night Owl", page_icon="🌙", layout="wide")
OUT = ROOT / "outputs"
fc = pd.read_csv(OUT / "forecast.csv")
bt = pd.read_csv(OUT / "forecast_backtest.csv")
city = pd.read_csv(OUT / "forecast_city.csv")
users = pd.read_csv(OUT / "night_users_day_orders.csv").set_index("user_type")
past, future = fc[fc.actual.notna()], fc[fc.forecast.notna()]

st.title("Night orders: the next 4 weeks")
st.caption("23 Nov to 20 Dec 2026 (weeks 17 to 20), based on the 8 weeks since launch.")
st.markdown("**Night demand has levelled off. Expect about "
            f"{future.forecast.iloc[0]:,.0f} orders a week, no growth, if nothing changes.**")

a, b, c = st.columns(3)
a.metric("Expected orders, 4 weeks", f"{future.forecast.sum():,.0f}")
b.metric("Per night, all stores", f"{future.per_night.iloc[0]:,.0f}")
c.metric("Per store per night", f"{future.orders_per_store_night.iloc[0]:.1f}",
         help="A store needs about 47 a night to cover its ₹2,300 cost with today's mix of free and paid delivery.")

line = pd.concat([past.assign(value=past.actual, kind="Actual"),
                  past.tail(1).assign(value=past.actual.iloc[-1], kind="Forecast"),
                  future.assign(value=future.forecast, kind="Forecast")])
x = alt.X("week:O", title="Week (9 = launch)", axis=alt.Axis(labelAngle=0))
chart = (alt.Chart(future).mark_area(color=BLUE, opacity=0.15).encode(x=x, y=alt.Y("low:Q", title=None), y2="high:Q")
         + alt.Chart(line).mark_line(color=BLUE, strokeWidth=2, point=alt.OverlayMarkDef(size=70, filled=True, color=BLUE)).encode(
             x=x, y=alt.Y("value:Q", scale=alt.Scale(domain=[0, 4500]), axis=alt.Axis(format=",.0f", tickCount=5)),
             strokeDash=alt.StrokeDash("kind:N", scale=alt.Scale(domain=["Actual", "Forecast"], range=[[1, 0], [6, 4]])),
             tooltip=[alt.Tooltip("week", title="Week"), alt.Tooltip("kind", title="Type"),
                      alt.Tooltip("value", title="Night orders", format=",.0f")]))
st.subheader("Night orders per week")
st.altair_chart(style(chart, 320), width="stretch")
st.caption("Shaded area: 95% range for a single week. The forecast assumes the same stores and prices, "
           "with half of users still getting free delivery.")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("By city")
    st.dataframe(pd.DataFrame({"City": city.city, "Orders, 4 weeks": city.forecast_4_weeks.map("{:,.0f}".format),
                               "Per store per night": city.orders_per_store_night.map("{:.1f}".format)}),
                 hide_index=True, width="stretch")
with right:
    st.subheader("How the method was chosen")
    st.dataframe(pd.DataFrame({"Method": bt.method, "Average error": bt.avg_error_pct.map("{:.2f}%".format),
                               "Worst error": bt.worst_error_pct.map("{:.2f}%".format)}), hide_index=True, width="stretch")
    st.caption("Each method predicted weeks it had not seen. The one with the lowest average error is used.")

st.divider()
st.subheader("Do night users order more during the day too?")
st.markdown("**No.** Since launch, night users and other users place the same number of day orders.")
st.dataframe(pd.DataFrame({"": users.index, "Customers": users.customers.map("{:,}".format),
                           "Day orders each, 8 weeks before launch": users.before.map("{:.2f}".format),
                           "Day orders each, 8 weeks after launch": users.after.map("{:.2f}".format)}),
             hide_index=True, width="stretch")
