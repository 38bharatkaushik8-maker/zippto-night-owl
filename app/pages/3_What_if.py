"""What-if page: change the fee, volume and store cost, and see night profit by city."""
import altair as alt
import pandas as pd
import streamlit as st

from lib.data import ROOT, style

st.set_page_config(page_title="What-if | Zippto Night Owl", page_icon="🌙", layout="wide")
NIGHTS, STORES = 56, 4                       # nights since launch, night stores per city
GOOD, BAD, INK = "#257de0", "#f47230", "#191919"


def scenario(fee, extra_pct, store_cost, cities):
    """Night profit per city over 8 weeks if every customer paid `fee`.

    The experiment measured behaviour at ₹0 and ₹25. Between them we draw a straight line."""
    t = pd.read_csv(ROOT / "outputs" / "whatif_city.csv")
    t["orders_all"] = t.orders / t.users * t.city_users          # as if the whole city were in this group
    t["ex_fee"] = t.margin_ex_fee / t.orders
    p = t.pivot(index="city", columns="experiment_group", values=["orders_all", "ex_fee"])
    s = fee / 25
    mix = lambda col: p[col]["free_delivery"] * (1 - s) + p[col]["control"] * s
    r = pd.DataFrame({"orders": mix("orders_all") * (1 + extra_pct / 100), "per_order": mix("ex_fee") + fee})
    r = r[r.index.isin(cities)]
    r["cost"] = NIGHTS * STORES * store_cost
    r["profit"] = r.orders * r.per_order - r.cost
    r["per_store_night"] = r.orders / (NIGHTS * STORES)
    r["break_even"] = store_cost / r.per_order
    return r.reset_index()


def rupees(v):
    sign = "-" if v < 0 else ""
    return f"{sign}₹{abs(v) / 1e5:,.2f} lakh" if abs(v) >= 1e5 else f"{sign}₹{abs(v):,.0f}"


st.title("What if we changed night delivery?")
st.caption("Estimated night profit over 8 weeks, after rider, packaging and night store costs.")
ALL = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]
a, b, c = st.columns(3, gap="large")
fee = a.slider("Delivery fee for everyone (₹)", 0, 25, 25, help="The experiment only tested ₹0 and ₹25, so the slider stops there.")
extra = b.slider("Change in night orders (%)", -30, 60, 0, step=5)
cost = c.slider("Store cost per night (₹)", 1000, 3000, 2300, step=100)
cities = st.multiselect("Cities kept open at night", ALL, default=ALL)
if not cities:
    st.info("Pick at least one city.")
    st.stop()

r = scenario(fee, extra, cost, cities)
x, y, z = st.columns(3)
x.metric("Night profit, 8 weeks", rupees(r.profit.sum()))
y.metric("Orders per store per night", f"{r.per_store_night.mean():.1f}")
z.metric("Cities making money", f"{(r.profit > 0).sum()} of {len(r)}")

r["label"] = r.profit.map(rupees)
r["result"] = r.profit.gt(0).map({True: "Profit", False: "Loss"})
bars = alt.Chart(r).mark_bar(cornerRadiusEnd=4, size=26).encode(
    y=alt.Y("city:N", title=None, sort=ALL), x=alt.X("profit:Q", title="Night profit (₹)", axis=alt.Axis(format="~s", tickCount=6)),
    color=alt.Color("result:N", scale=alt.Scale(domain=["Profit", "Loss"], range=[GOOD, BAD])),
    tooltip=[alt.Tooltip("city", title="City"), alt.Tooltip("label", title="Night profit")])
zero = alt.Chart(pd.DataFrame({"v": [0]})).mark_rule(color=INK).encode(x="v:Q")
st.subheader("Night profit by city")
st.altair_chart(style(bars + zero, 70 + 48 * len(r)), width="stretch")
st.dataframe(pd.DataFrame({"City": r.city, "Night profit": r.label, "Orders per store per night": r.per_store_night.map("{:.1f}".format),
                           "Needed to break even": r.break_even.map("{:.1f}".format),
                           "Margin per order before store cost": r.per_order.map("₹{:.2f}".format)}), hide_index=True, width="stretch")
st.caption("These are estimates. ₹0 and ₹25 come from the experiment, and fees in between assume a straight line. "
           "Figures use the full 8 weeks, so low-fee results include the early launch boost that later faded.")
