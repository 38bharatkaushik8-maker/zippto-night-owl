"""Shared analysis base: delivered orders since launch with contribution margin.

Used by the M2, M3 and M4 notebooks so the margin is computed in one place.

Definitions (questions.md, cost_sheet.json):
    night        = 00:00 to 03:59 IST
    since launch = on or after 2026-09-28 00:00 IST
    net revenue  = 0.22 * (gmv - discount) + delivery_fee
    CM           = net revenue - rider cost (by order hour) - packaging - night store cost
    night store cost = INR 2,300 per night-enabled store per night since launch,
                       spread over that store-night's orders; store-nights with
                       no orders keep their cost (full store x night calendar).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LAUNCH_DATE = "2026-09-28"


def load_data():
    """Load cleaned orders and refunds plus the reference files."""
    clean = ROOT / "data" / "clean"
    if not (clean / "orders_clean.csv").exists():
        raise FileNotFoundError("Run notebook 01 (or src/clean.py) first to create data/clean/")
    orders = pd.read_csv(clean / "orders_clean.csv", parse_dates=["created_at_ist"])
    refunds = pd.read_csv(clean / "refunds_clean.csv", parse_dates=["created_at_ist"])
    raw = ROOT / "data" / "raw"
    ref = {
        "stores": pd.read_csv(raw / "stores.csv"),
        "customers": pd.read_csv(raw / "customers.csv", parse_dates=["signup_date"]),
        "exp": pd.read_csv(raw / "experiment_assignment.csv"),
        "rider_cost": pd.read_csv(raw / "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order,
        "costs": json.load(open(raw / "cost_sheet.json")),
    }
    return orders, refunds, ref


def analysis_base(orders, refunds):
    """Delivered orders since launch, with band (night/day) and refunded GMV."""
    d = orders[(orders.status == "DELIVERED") & orders.since_launch].copy()
    d["band"] = np.where(d.is_night, "night", "day")
    d["refund"] = -d.order_id.map(refunds.groupby("order_id").refund_gmv.sum()).fillna(0)
    return d


def night_calendar(orders, d, stores, costs):
    """One row per night-enabled store per night since launch, with its order count."""
    nights = pd.date_range(LAUNCH_DATE, orders.created_at_ist.max().normalize(), freq="D")
    ns = stores[stores.night_enabled]
    cal = pd.MultiIndex.from_product([ns.store_id, nights], names=["store_id", "night"]).to_frame(index=False)
    cal["cost"] = costs["night_store_cost_per_store_per_night_inr"]
    cal = cal.merge(stores[["store_id", "city"]], on="store_id")
    nd = d[d.is_night].assign(night=lambda x: x.created_at_ist.dt.normalize())
    counts = nd.groupby(["store_id", "night"]).size().rename("n").reset_index()
    return cal.merge(counts, how="left", on=["store_id", "night"]).fillna({"n": 0}), nights


def allocate_store_cost(d, cal):
    """Spread each store-night's cost over its own orders.

    A store-night with no orders has its cost spread over that city's night
    orders, so the total always ties to the calendar."""
    nd = d[d.is_night].assign(night=lambda x: x.created_at_ist.dt.normalize())
    nd = nd.merge(cal[["store_id", "night", "cost", "n"]], on=["store_id", "night"])
    nd["store_cost"] = nd.cost / nd.n
    empty = cal[cal.n == 0].groupby("city").cost.sum()
    nd["store_cost"] += nd.city.map(empty / nd.groupby("city").size()).fillna(0)
    out = d.merge(nd[["order_id", "store_cost"]], how="left", on="order_id")
    out["store_cost"] = out.store_cost.fillna(0)
    assert abs(out.store_cost.sum() - cal.cost.sum()) < 1, "store cost does not tie to calendar"
    return out


def add_margin(d, rider_cost, costs):
    """Net revenue, rider, packaging and contribution margin per order."""
    d = d.copy()
    d["net_revenue"] = costs["gross_margin_on_goods"] * (d.gmv - d.discount) + d.delivery_fee
    d["rider_cost"] = d.hour_ist.map(rider_cost)
    d["packaging"] = costs["packaging_cost_per_order"]
    d["cm_before_store"] = d.net_revenue - d.rider_cost - d.packaging
    d["cm"] = d.cm_before_store - d.store_cost
    return d


def build():
    """Everything in one call: returns (orders, refunds, d, cal, nights, ref)."""
    orders, refunds, ref = load_data()
    d = analysis_base(orders, refunds)
    cal, nights = night_calendar(orders, d, ref["stores"], ref["costs"])
    d = allocate_store_cost(d, cal)
    d = add_margin(d, ref["rider_cost"], ref["costs"])
    return orders, refunds, d, cal, nights, ref
