"""Zippto Night Owl dashboard (M5). Run from the repo root: streamlit run app/Home.py"""
import altair as alt
import streamlit as st

from lib.data import BAND_LABEL, BLUE, METRICS, ORANGE, filter_row, load, style, summarise

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")
BAND_SCALE = alt.Scale(domain=list(BAND_LABEL.values()), range=[ORANGE, BLUE])
LEVELS = [("city", "City"), ("store_id", "Store"), ("hour_band", "Hour band")]



def with_text(t, metric):
    """Readable value for tooltips and labels."""
    return t.assign(value=t[metric], label=t[metric].map(METRICS[metric][1]),
                    orders_label=t["Orders"].map("{:,}".format))


df = load()
st.title("Zippto Night Owl")
st.caption("Delivered orders since night delivery launched, 28 Sep to 22 Nov 2026 (weeks 9 to 16). "
           "Night is midnight to 4 AM IST.")

view = filter_row(df)
if view.empty:
    st.info("No orders match these filters. Remove one to see data.")
    st.stop()

include_store = st.toggle(
    "Include night store cost in margin", value=True,
    help="₹2,300 per night-enabled store per night, spread over that night's orders. "
         "Turn it off to compare experiment groups, because this cost is the same whichever group orders.")
margin_col = "cm" if include_store else "cm_before_store"

# ---- Headline numbers ----
total = summarise(view, margin_col=margin_col).iloc[0]
HELP = {
    "GMV": "Before refunds.",
    "Margin per order": "22% of (GMV - discount) + delivery fee - rider - packaging - night store cost. "
                        "Day has no store cost because the cost sheet gives none.",
    "On-time %": "Delivered within the promise: 15 minutes at night, 10 by day.",
    "Repeat rate": "Customers with 2 or more orders within the current filters.",
}
for box, name in zip(st.columns(6), ["Orders", "GMV", "AOV", "Margin per order", "Repeat rate", "On-time %"]):
    box.metric(name, METRICS[name][1](total[name]), help=HELP.get(name))

st.divider()
metric = st.segmented_control("Show in charts", list(METRICS), default="Margin per order") or "Margin per order"
fmt = METRICS[metric][0]
left, right = st.columns(2, gap="large")

# ---- By hour band ----
with left:
    st.subheader(f"{metric} by hour band")
    t = with_text(summarise(view, ["hour_band", "band_label"], margin_col), metric)
    st.altair_chart(style(
        alt.Chart(t).mark_bar(cornerRadiusEnd=4, size=26).encode(
            x=alt.X("hour_band:N", title="Hour of order (IST)", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("value:Q", title=None, axis=alt.Axis(format=fmt, tickCount=5)),
            color=alt.Color("band_label:N", scale=BAND_SCALE),
            tooltip=[alt.Tooltip("hour_band", title="Hours"), alt.Tooltip("label", title=metric),
                     alt.Tooltip("orders_label", title="Orders")])), width="stretch")

# ---- By week ----
with right:
    st.subheader(f"{metric} by week")
    t = with_text(summarise(view, ["week", "band_label"], margin_col), metric)
    st.altair_chart(style(
        alt.Chart(t).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=70, filled=True)).encode(
            x=alt.X("week:O", title="Week (9 = launch)", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("value:Q", title=None, axis=alt.Axis(format=fmt, tickCount=5)),
            color=alt.Color("band_label:N", scale=BAND_SCALE),
            tooltip=[alt.Tooltip("week", title="Week"), alt.Tooltip("band_label", title="Band"),
                     alt.Tooltip("label", title=metric), alt.Tooltip("orders_label", title="Orders")])),
        width="stretch")

# ---- Drill-down: city -> store -> hour band ----
path = st.session_state.setdefault("path", [])


def go_to(depth):
    st.session_state.path = st.session_state.path[:depth]


drill = view
for (col, _), value in zip(LEVELS, path):
    drill = drill[drill[col] == value]
if drill.empty:                       # a filter removed the place we had drilled into
    go_to(0)
    st.rerun()

level = len(path)
col, level_name = LEVELS[level]
st.subheader(f"Drill down: {metric} by {level_name.lower()}")
crumbs = st.columns([1, 1, 1, 5])
crumbs[0].button("All cities", on_click=go_to, args=(0,), disabled=level == 0, width="stretch")
for i, value in enumerate(path):
    crumbs[i + 1].button(value, on_click=go_to, args=(i + 1,), disabled=i + 1 == level, width="stretch",
                         key=f"crumb_{i}")
st.caption("Click a bar to open it: city, then store, then hour band." if level < 2
           else "Lowest level. Use the buttons above to go back.")

t = with_text(summarise(drill, [col, "band_label"], margin_col), metric)
pick = alt.selection_point(name="pick", fields=[col], on="click", empty=True)
bars = alt.Chart(t).mark_bar(cornerRadiusEnd=4, cursor="pointer" if level < 2 else "default").encode(
    y=alt.Y(f"{col}:N", title=None, axis=alt.Axis(labelLimit=160)),
    yOffset=alt.YOffset("band_label:N", sort=list(BAND_LABEL.values())),
    x=alt.X("value:Q", title=metric, axis=alt.Axis(format=fmt, tickCount=6)),
    color=alt.Color("band_label:N", scale=BAND_SCALE),
    tooltip=[alt.Tooltip(col, title=level_name), alt.Tooltip("band_label", title="Band"),
             alt.Tooltip("label", title=metric), alt.Tooltip("orders_label", title="Orders")])
height = max(170, 52 * t[col].nunique() + 70)
if level < 2:
    event = st.altair_chart(style(bars.add_params(pick), height), width="stretch",
                            on_select="rerun", key="drill_" + "_".join(["top"] + path))
    chosen = event.selection.get("pick") or []
    if chosen and chosen[0].get(col):
        st.session_state.path = path + [chosen[0][col]]
        st.rerun()
else:
    st.altair_chart(style(bars, height), width="stretch")

table = summarise(drill, [col, "band_label"], margin_col).rename(columns={col: level_name, "band_label": "Band"})
st.dataframe(table.style.format({m: f for m, (_, f) in METRICS.items()}), hide_index=True, width="stretch")
st.download_button("Download this table (CSV)", table.round(4).to_csv(index=False), "night_owl_table.csv", "text/csv")
