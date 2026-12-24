"""Data loading, filters and metrics shared by every page of the app."""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "clean" / "dashboard_orders.parquet"

BLUE, ORANGE = "#257de0", "#f47230"          # day, night
INK, MUTE, GRID = "#191919", "#666666", "#e5e5e5"

BAND_LABEL = {"night": "Night (12-4 AM)", "day": "Day"}
GROUP_LABEL = {"free_delivery": "Free delivery", "control": "Control"}

# name -> (d3 axis format, python formatter)
METRICS = {
    "Margin per order": ("~s", lambda v: f"{'-' if v < 0 else ''}₹{abs(v):,.2f}"),
    "Orders": (",.0f", lambda v: f"{v:,.0f}"),
    "GMV": ("~s", lambda v: f"₹{v / 1e7:,.2f} cr" if v >= 1e7 else f"₹{v / 1e5:,.2f} lakh"),
    "AOV": (",.0f", lambda v: f"₹{v:,.2f}"),
    "On-time %": (".0f", lambda v: f"{v:.2f}%"),
    "Repeat rate": (".0f", lambda v: f"{v:.2f}%"),
}


@st.cache_data(show_spinner="Loading orders...")
def load() -> pd.DataFrame:
    df = pd.read_parquet(DATA)
    df["band_label"] = df.band.map(BAND_LABEL)
    df["group_label"] = df.experiment_group.map(GROUP_LABEL)
    for c in ["city", "store_id", "hour_band", "band", "band_label", "group_label"]:
        df[c] = df[c].astype("category")
    return df


def filter_row(df: pd.DataFrame) -> pd.DataFrame:
    """One row of filters above the charts. An empty box means everything."""
    a, b, c, d, e = st.columns(5)
    picks = {
        "city": a.multiselect("City", sorted(df.city.unique()), placeholder="All cities"),
        "band_label": b.multiselect("Night or day", list(BAND_LABEL.values()), placeholder="Both"),
        "hour_band": c.multiselect("Hour band (IST)", sorted(df.hour_band.unique()), placeholder="All hours"),
        "week": d.multiselect("Week", sorted(df.week.unique()), placeholder="All weeks",
                              help="Week 9 starts 28 Sep 2026, when night delivery launched."),
        "group_label": e.multiselect("Experiment group", list(GROUP_LABEL.values()), placeholder="Both groups"),
    }
    for col, chosen in picks.items():
        if chosen:
            df = df[df[col].isin(chosen)]
    return df


def summarise(df: pd.DataFrame, by: list[str] | None = None, margin_col: str = "cm") -> pd.DataFrame:
    """The six dashboard metrics, overall or per group.

    Repeat rate = share of customers with 2+ orders within the rows given."""
    by = by or []
    key = by if by else [pd.Series("All", index=df.index, name="all")]
    g = df.groupby(key, observed=True)
    out = pd.DataFrame({
        "Orders": g.size(), "GMV": g.gmv.sum(), "AOV": g.gmv.mean(),
        "Margin per order": g[margin_col].mean(), "On-time %": g.on_time.mean() * 100,
    })
    per_customer = df.groupby(key + ["customer_id"], observed=True).size()
    out["Repeat rate"] = per_customer.ge(2).groupby(level=list(range(len(key))), observed=True).mean() * 100
    return out.reset_index()


def style(chart, height=290):
    """Common look for every chart."""
    return (chart.properties(height=height)
            .configure_view(strokeWidth=0)
            .configure_axis(labelColor=MUTE, titleColor=MUTE, gridColor=GRID, domain=False, ticks=False,
                            labelFontSize=12, titleFontWeight="normal")
            .configure_legend(orient="top", title=None, labelColor=INK, labelFontSize=12))
