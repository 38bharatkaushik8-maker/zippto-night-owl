"""Build data/clean/dashboard_orders.csv and .parquet for the M5 dashboard.

One row per delivered order since launch. Run after src/clean.py:
    python src/dashboard_data.py
"""
import pandas as pd

import margin

BANDS = ["00-01", "01-02", "02-03", "03-04", "04-08", "08-12", "12-16", "16-20", "20-24"]


def main():
    orders, refunds, d, cal, nights, ref = margin.build()
    d = d.merge(ref["exp"][["customer_id", "experiment_group"]], on="customer_id", how="left", validate="m:1")
    day = d.created_at_ist.dt.normalize()
    d["order_date"] = day.dt.strftime("%Y-%m-%d")
    d["week"] = (day - pd.Timestamp("2026-08-03")).dt.days // 7 + 1
    d["hour_band"] = pd.cut(d.hour_ist, [-1, 0, 1, 2, 3, 7, 11, 15, 19, 23], labels=BANDS).astype(str)
    d["on_time"] = (d.delivered_minutes <= d.promised_minutes).astype(int)
    # 1 if this customer has 2+ orders in the same band (night or day) since launch
    d["repeat_customer"] = (d.groupby(["customer_id", "band"]).order_id.transform("size") >= 2).astype(int)
    cols = ["order_id", "customer_id", "store_id", "city", "order_date", "week", "hour_ist", "hour_band",
            "band", "experiment_group", "gmv", "discount", "delivery_fee", "refund", "net_revenue",
            "rider_cost", "packaging", "store_cost", "cm_before_store", "cm", "on_time", "repeat_customer"]
    out = d[cols].round(4)
    assert out.notna().all().all() and out.order_id.is_unique
    path = margin.ROOT / "data" / "clean" / "dashboard_orders.csv"
    out.to_csv(path, index=False)
    out.to_parquet(path.with_suffix(".parquet"), index=False)   # small copy that the app loads
    for f in (path, path.with_suffix(".parquet")):
        print(f"{len(out):,} rows, {f.stat().st_size / 1e6:.1f} MB -> {f.name}")
    # Assigned users per group (includes users who never ordered), for the Experiment page
    users = ref["exp"].experiment_group.value_counts().rename_axis("experiment_group").rename("assigned_users")
    users.to_csv(margin.ROOT / "outputs" / "experiment_groups.csv")

    # What-if page: night results per city and group, with the delivery fee taken out
    who = ref["exp"].merge(ref["customers"][["customer_id", "city"]], on="customer_id")
    n = out[out.band == "night"]
    w = n.groupby(["city", "experiment_group"]).agg(orders=("order_id", "size"), margin=("cm_before_store", "sum"),
                                                     fees=("delivery_fee", "sum"))
    w["margin_ex_fee"] = w.margin - w.fees
    w["users"] = who.groupby(["city", "experiment_group"]).size()
    w["city_users"] = w.groupby("city").users.transform("sum")
    w[["users", "city_users", "orders", "margin_ex_fee"]].round(2).to_csv(margin.ROOT / "outputs" / "whatif_city.csv")

    # Ask the data page: all 16 weeks of cleaned orders, and every assigned customer
    clean = margin.ROOT / "data" / "clean"
    full = orders.assign(order_date=orders.created_at_ist.dt.strftime("%Y-%m-%d"),
                         week=(orders.created_at_ist.dt.normalize() - pd.Timestamp("2026-08-03")).dt.days // 7 + 1)
    full[["order_id", "customer_id", "store_id", "city", "order_date", "week", "hour_ist", "status", "gmv",
          "discount", "delivery_fee"]].to_parquet(clean / "all_orders.parquet", index=False)
    who.merge(ref["customers"][["customer_id", "signup_date"]], on="customer_id")[
        ["customer_id", "city", "experiment_group", "signup_date"]].assign(
        signup_date=lambda x: x.signup_date.dt.strftime("%Y-%m-%d")).to_parquet(clean / "customers_app.parquet", index=False)


if __name__ == "__main__":
    main()
