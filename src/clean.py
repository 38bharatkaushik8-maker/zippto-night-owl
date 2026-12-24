"""Clean the Zippto Night Owl raw files (M1 data quality).

Run from the repo root:
    python src/clean.py

Reads   data/raw/            orders.csv, stores.csv, riders.csv, customers.csv
Writes  data/clean/orders_clean.csv   one row per order (DELIVERED and CANCELLED)
        data/clean/refunds_clean.csv  one row per refund, linked to its order_id
        outputs/data_quality_log.csv  every cleaning step, with counts before and after
        outputs/run_log.txt           timestamped run record
"""
import logging
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
OUT = ROOT / "outputs"

LAUNCH_IST = pd.Timestamp("2026-09-28 00:00:00")  # night delivery launch, IST
NIGHT_END_HOUR = 4                                  # night = 00:00 to 03:59 IST

CITY_MAP = {
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}

log_rows = []


def record(step, issue, rule, before, removed, changed, action):
    """Add one row to the data quality log and the run log."""
    after = before - removed
    log_rows.append({
        "step": step, "issue": issue, "rule": rule,
        "rows_before": before, "rows_removed": removed,
        "rows_changed": changed, "rows_after": after, "action": action,
    })
    logging.info("step %s | %s | before=%d removed=%d changed=%d after=%d",
                 step, issue, before, removed, changed, after)


def main():
    OUT.mkdir(exist_ok=True)
    CLEAN.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=OUT / "run_log.txt", filemode="w",
                        level=logging.INFO, format="%(asctime)s %(message)s")

    raw = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
    n_raw = len(raw)
    logging.info("orders.csv loaded: %d rows", n_raw)
    utc_raw = int(raw["created_at"].str.endswith("Z").sum())  # Q11, raw file

    df = raw
    n = len(df)

    # 1. Test orders (customer C_TEST_QA, GMV 1.0, not real demand)
    is_test = df["is_test"].str.strip().str.lower().eq("true")
    n_test = int(is_test.sum())
    df = df[~is_test]
    record(1, "test orders", "is_test = True", n, n_test, 0, "removed")
    n = len(df)

    # 2. City spellings: trim, lowercase, map variants to the 4 canonical cities
    canon = df["city"].str.strip().str.lower().map(CITY_MAP)
    unmapped = sorted(df.loc[canon.isna(), "city"].unique())
    if unmapped:
        raise ValueError(f"Unmapped city values: {unmapped}")
    n_city_changed = int((canon != df["city"]).sum())
    df = df.assign(city=canon)
    record(2, "city spellings", "trim, lowercase, map variants to 4 canonical cities",
           n, 0, n_city_changed, "standardised")

    # 3. Timestamps: legacy_pos rows end in 'Z' and are UTC; app rows are IST.
    was_utc = df["created_at"].str.endswith("Z")
    n_utc = int(was_utc.sum())
    ts = pd.to_datetime(df["created_at"].str.rstrip("Z").str.replace("T", " ", regex=False))
    ts = ts.where(~was_utc, ts + pd.Timedelta(hours=5, minutes=30))
    df = df.assign(created_at_ist=ts, was_utc=was_utc)
    record(3, "UTC timestamps mixed with IST",
           "legacy_pos rows ending in 'Z' are UTC: add 5h30m to get IST",
           n, 0, n_utc, "converted to IST")

    # 4. Split refunds out. Refund rows are status REFUNDED, order_id ends in
    #    '-R', GMV is negative. Link each refund to its original order_id.
    is_refund = df["status"].eq("REFUNDED")
    refunds = df[is_refund].copy()
    orders = df[~is_refund].copy()
    refunds["order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refunds["refund_gmv"] = refunds["gmv"].astype(float)
    record(4, "refunds as REFUNDED rows with -R suffix",
           "split into refunds table, order_id without '-R', negative GMV kept",
           n, int(is_refund.sum()), 0, "moved to refunds table")
    n_orders_before = len(orders)

    # 5. Exact duplicate order rows. Case variants of the city (Mumbai vs mumbai)
    #    hid these until step 2 ran.
    n_exact_orders = int(orders.duplicated().sum())
    orders = orders.drop_duplicates()
    record(5, "exact duplicate order rows",
           "identical on all columns after city standardisation, keep first",
           n_orders_before, n_exact_orders, 0, "removed")
    n_o = len(orders)

    # 6. Same order in both systems (app in IST, legacy_pos in UTC).
    #    After step 3 the times match, so keep one copy and prefer the app row.
    orders = orders.assign(_rank=(orders["source_system"] != "app").astype(int))
    orders = orders.sort_values(["order_id", "_rank"], kind="stable")
    n_cross_orders = int(orders["order_id"].duplicated().sum())
    orders = orders.drop_duplicates("order_id", keep="first").drop(columns="_rank")
    record(6, "same order logged in app and legacy_pos",
           "duplicate order_id after IST conversion, keep the app row",
           n_o, n_cross_orders, 0, "removed")
    assert orders["order_id"].is_unique

    # 7. Refund duplicates: some are in both systems, others repeat within one system.
    n_refund_before = len(refunds)
    n_exact_ref = int(refunds.duplicated(["order_id", "refund_gmv", "created_at_ist"]).sum())
    refunds = refunds.drop_duplicates(["order_id", "refund_gmv", "created_at_ist"])
    record(7, "duplicate refund rows (same system or both)",
           "duplicate on linked order_id, refund amount and IST time, keep first",
           n_refund_before, n_exact_ref, 0, "removed")

    # 8. Every refund must link to an order that survived cleaning
    linked = refunds["order_id"].isin(orders["order_id"])
    n_unlinked = int((~linked).sum())
    record(8, "refunds with no matching order", "order_id must exist in cleaned orders",
           len(refunds), n_unlinked, 0, "removed if any")
    refunds = refunds[linked]

    # 9. Rider and store city must match the order city
    riders = pd.read_csv(RAW / "riders.csv", dtype=str)
    stores = pd.read_csv(RAW / "stores.csv", dtype=str)
    rider_city = orders["rider_id"].map(dict(zip(riders["rider_id"], riders["city"])))
    store_city = orders["store_id"].map(dict(zip(stores["store_id"], stores["city"])))
    n_rider_bad = int((rider_city.isna() | (rider_city != orders["city"])).sum())
    n_store_bad = int((store_city.isna() | (store_city != orders["city"])).sum())
    record(9, "rider city vs order city",
           "rider_id must be in riders.csv and in the same city as the order",
           len(orders), 0, n_rider_bad, "checked, 0 means clean")
    record(10, "store city vs order city",
           "store_id must be in stores.csv and in the same city as the order",
           len(orders), 0, n_store_bad, "checked, 0 means clean")

    # 10. Customer must exist in customers.csv
    customers = pd.read_csv(RAW / "customers.csv", dtype=str)
    unknown = ~orders["customer_id"].isin(customers["customer_id"])
    n_unknown = int(unknown.sum())
    n_before_cust = len(orders)
    orders = orders[~unknown]
    record(11, "orders from unknown customers", "customer_id must be in customers.csv",
           n_before_cust, n_unknown, 0, "removed if any")

    # 11. Analysis fields. Status is kept; filtering to DELIVERED happens in analysis.
    orders = orders.assign(
        created_at_ist=orders["created_at_ist"],
        hour_ist=orders["created_at_ist"].dt.hour,
    )
    orders["is_night"] = orders["hour_ist"] < NIGHT_END_HOUR
    orders["since_launch"] = orders["created_at_ist"] >= LAUNCH_IST
    for col in ["gmv", "discount", "delivery_fee", "promised_minutes"]:
        orders[col] = orders[col].astype(float)
    orders["delivered_minutes"] = pd.to_numeric(orders["delivered_minutes"], errors="coerce")

    order_cols = ["order_id", "customer_id", "store_id", "rider_id", "city",
                  "created_at_ist", "hour_ist", "is_night", "since_launch",
                  "was_utc", "source_system", "status", "gmv", "discount",
                  "delivery_fee", "promo_code", "promised_minutes", "delivered_minutes"]
    orders[order_cols].to_csv(CLEAN / "orders_clean.csv", index=False)

    refund_cols = ["order_id", "refund_gmv", "created_at_ist", "source_system"]
    refunds[refund_cols].to_csv(CLEAN / "refunds_clean.csv", index=False)

    pd.DataFrame(log_rows).to_csv(OUT / "data_quality_log.csv", index=False)

    # Headline numbers, used by the answer table
    delivered = int((orders["status"] == "DELIVERED").sum())
    dup_total = n_exact_orders + n_cross_orders + n_exact_ref
    print(f"Raw rows:                          {n_raw:,}")
    print(f"Test orders removed:               {n_test:,}")
    print(f"Exact duplicate order rows:        {n_exact_orders:,}")
    print(f"Same order in both systems:        {n_cross_orders:,}")
    print(f"Duplicate refund rows:             {n_exact_ref:,}")
    print(f"Delivered orders after cleaning: {delivered:,}")
    print(f"Duplicate rows removed (orders + refunds): {dup_total:,}")
    print(f"Raw rows with UTC timestamps:    {utc_raw:,}")
    print(f"Refunds after cleaning:            {len(refunds):,}")
    print(f"Rider/store city failures:         {n_rider_bad} / {n_store_bad}")
    print("Wrote data/clean/, outputs/data_quality_log.csv, outputs/run_log.txt")


if __name__ == "__main__":
    main()
