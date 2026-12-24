"""Recheck the six AI mistakes described in report/m7_ai_judgment.md against the data.

Run after src/clean.py:  python tests/check_ai_claims.py"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import margin  # noqa: E402

orders, refunds, d, cal, nights, ref = margin.build()
night = d[d.is_night].copy()

print("1. Are high-volume stores profitable at night?")
s = night.groupby("store_id").agg(orders=("cm", "size"), margin_per_order=("cm", "mean"))
s["orders_per_night"] = s.orders / len(nights)
top = s.sort_values("orders_per_night").iloc[-1]
print(f"   {(s.margin_per_order < 0).sum()} of {len(s)} stores lose money. The busiest, {top.name}, gets "
      f"{top.orders_per_night:.1f} orders a night and makes INR {top.margin_per_order:.2f} per order.")

print("2. Does rounding early change the lift?")
per_user = night.merge(ref["exp"], on="customer_id").groupby("experiment_group").size() / ref["exp"].experiment_group.value_counts()
free, control = per_user["free_delivery"], per_user["control"]
print(f"   Full precision {(free / control - 1) * 100:.2f}%, from rounded values "
      f"{(round(free, 4) / round(control, 4) - 1) * 100:.2f}%.")

print("3. Were all repeated order IDs logged in both systems?")
raw = pd.read_csv(ROOT / "data" / "raw" / "orders.csv", dtype=str, keep_default_na=False)
g = raw.groupby("order_id").source_system.agg(["size", "nunique"])
g = g[g["size"] > 1]
print(f"   {len(g):,} IDs repeat: {(g['nunique'] > 1).sum():,} in both systems, {(g['nunique'] == 1).sum():,} within one system.")

print("4. Were all duplicate refunds logged in both systems?")
rf = raw[raw.status == "REFUNDED"].groupby("order_id").source_system.agg(["size", "nunique"])
rf = rf[rf["size"] > 1]
print(f"   {len(rf)} refunds repeat: {(rf['nunique'] > 1).sum()} in both systems, {(rf['nunique'] == 1).sum()} within one system.")

print("5. Do night deliveries slow down in busy hours?")
night["date"] = night.created_at_ist.dt.normalize()
night["load"] = night.groupby(["store_id", "date", "hour_ist"]).order_id.transform("size")
night["orders_in_that_hour"] = pd.cut(night.load, [0, 5, 10, 15, 20, 100], labels=["1-5", "6-10", "11-15", "16-20", "21+"])
for band, minutes in night.groupby("orders_in_that_hour", observed=True).delivered_minutes.mean().items():
    print(f"   {band:>5} orders at the store in that hour: {minutes:.2f} minutes")

print("6. Which forecast method had the lowest back-test error?")
for r in pd.read_csv(ROOT / "outputs" / "forecast_backtest.csv").itertuples():
    print(f"   {r.method}: {r.avg_error_pct}%")
