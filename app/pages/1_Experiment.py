"""Experiment page (M4): free night delivery vs control."""
import altair as alt
import pandas as pd
import streamlit as st

from lib.data import BLUE, GROUP_LABEL, INK, ROOT, load, style

st.set_page_config(page_title="Experiment | Zippto Night Owl", page_icon="🌙", layout="wide")
OUT = ROOT / "outputs"
COLORS = alt.Scale(domain=list(GROUP_LABEL.values()), range=["#6a4ce2", "#00b894"])


@st.cache_data
def results():
    return (pd.read_csv(OUT / "experiment_results.csv").set_index("metric"),
            pd.read_csv(OUT / "experiment_weekly_lift.csv"),
            pd.read_csv(OUT / "experiment_groups.csv").set_index("experiment_group").assigned_users)



res, weekly, users = results()
df = load()
night = df[df.band == "night"]
g = night.groupby("experiment_group", observed=True)
per_user = pd.DataFrame({
    "conv": g.customer_id.nunique() / users * 100,
    "orders": g.size() / users,
    "aov": g.gmv.mean(),
    "margin_order": g.cm_before_store.mean(),
    "margin_user": g.cm_before_store.sum() / users,
})
f, c = per_user.loc["free_delivery"], per_user.loc["control"]
lift = (f.orders / c.orders - 1) * 100
needed = (c.margin_user / f.margin_order / c.orders - 1) * 100

st.title("Did free night delivery work?")
st.caption(f"{users['free_delivery']:,} users paid ₹0 for night delivery and {users['control']:,} paid ₹25. "
           "Each user was assigned once, on 28 Sep 2026. Margins here are before the night store cost, "
           "which is the same whichever group orders.")
st.markdown(f"**No. It raised night orders by {lift:.2f}%, but the lift faded to about zero by week 16, "
            f"and each user earned Zippto ₹{c.margin_user - f.margin_user:.2f} less.**")

a, b, d = st.columns(3)
a.metric("Night orders per user", f"{f.orders:.3f}", f"{lift:+.2f}% vs control ({c.orders:.3f})")
b.metric("Margin per user", f"₹{f.margin_user:.2f}", f"-₹{c.margin_user - f.margin_user:.2f} vs control (₹{c.margin_user:.2f})")
d.metric("Extra orders needed to break even", f"{needed:.0f}%", f"got {lift:.0f}%", delta_color="off", delta_arrow="off",
         help="How many more night orders per user free delivery needed to match control's margin.")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Night orders per user, by week")
    long = weekly.rename(columns={"free_orders_per_user": "Free delivery", "control_orders_per_user": "Control"}).melt(
        "week", ["Free delivery", "Control"], "group", "orders")
    st.altair_chart(style(alt.Chart(long).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=70, filled=True)).encode(
        x=alt.X("week:O", title="Week (9 = launch)", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("orders:Q", title=None, scale=alt.Scale(domain=[0, 0.12]), axis=alt.Axis(format=".2f", tickCount=5)),
        color=alt.Color("group:N", scale=COLORS),
        tooltip=[alt.Tooltip("week", title="Week"), alt.Tooltip("group", title="Group"),
                 alt.Tooltip("orders", title="Orders per user", format=".3f")])), width="stretch")
with right:
    st.subheader("Lift over control, by week")
    base = alt.Chart(weekly).encode(x=alt.X("week:O", title="Week (9 = launch)", axis=alt.Axis(labelAngle=0)))
    tip = [alt.Tooltip("week", title="Week"), alt.Tooltip("lift_pct", title="Lift %", format="+.1f"),
           alt.Tooltip("ci_low", title="CI low", format="+.1f"), alt.Tooltip("ci_high", title="CI high", format="+.1f")]
    chart = (base.mark_area(color=BLUE, opacity=0.15).encode(
                 y=alt.Y("ci_low:Q", title="Lift (%)", axis=alt.Axis(tickCount=6)), y2="ci_high:Q")
             + alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=INK).encode(y="y:Q")
             + base.mark_line(color=BLUE, strokeWidth=2, point=alt.OverlayMarkDef(size=70, filled=True, color=BLUE)).encode(
                 y="lift_pct:Q", tooltip=tip))
    st.altair_chart(style(chart), width="stretch")
    st.caption("Shaded area: 95% confidence interval. Where it reaches zero, there may be no effect.")

st.subheader("All results")


def line(label, free, ctrl, key, fmt):
    r = res.loc[key]
    return {"Metric": label, "Free delivery": free, "Control": ctrl, "Difference": fmt(r.estimate),
            "95% confidence interval": f"{fmt(r.ci_low)} to {fmt(r.ci_high)}",
            "Clear effect?": "Yes" if r.significant == "yes" else "No"}


rs = lambda v: f"{'-' if v < 0 else '+'}₹{abs(v):.2f}"
pts = lambda v: f"{v:+.2f} pts"
num = lambda v: f"{v:+.3f}"
day = df[df.band == "day"].groupby("experiment_group", observed=True).size() / users
st.dataframe(pd.DataFrame([
    line("Users who ordered at night", f"{f.conv:.2f}%", f"{c.conv:.2f}%", "Conversion: share of users with a night order (diff, pts)", pts),
    line("Night orders per user", f"{f.orders:.3f}", f"{c.orders:.3f}", "Frequency: night orders per user (diff)", num),
    line("Night order value (AOV)", f"₹{f.aov:.2f}", f"₹{c.aov:.2f}", "AOV per night order (diff, INR)", rs),
    line("Margin per night order", f"₹{f.margin_order:.2f}", f"₹{c.margin_order:.2f}", "Margin per night order before store cost (diff, INR)", rs),
    line("Margin per user", f"₹{f.margin_user:.2f}", f"₹{c.margin_user:.2f}", "Margin per assigned user before store cost (diff, INR)", rs),
    line("Day orders per user", f"{day['free_delivery']:.3f}", f"{day['control']:.3f}", "Day orders per user, cannibalisation check (diff)", num),
]), hide_index=True, width="stretch")
st.caption("'Clear effect' means the 95% confidence interval does not include zero. "
           "Per-user figures count every assigned user, including those who never ordered at night.")
