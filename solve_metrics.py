import json
import numpy as np
import pandas as pd

raw = pd.read_csv("orders.csv")
all_clean = pd.read_csv("orders_cleaned_all_status.csv")
deliv = pd.read_csv("orders_delivered_clean.csv")
stores = pd.read_csv("stores.csv")
rider_cost = pd.read_csv("cost_rider_by_hour.csv")
exp = pd.read_csv("experiment_assignment.csv")

with open("cost_sheet.json", "r", encoding="utf-8") as f:
    cost_cfg = json.load(f)

# Timestamps
all_clean["created_at_ist"] = pd.to_datetime(all_clean["created_at_ist"], errors="coerce")
deliv["created_at_ist"] = pd.to_datetime(deliv["created_at_ist"], errors="coerce")
launch_ts = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")

deliv["hour_ist"] = deliv["created_at_ist"].dt.hour
deliv["is_night"] = deliv["hour_ist"].between(0, 3)
deliv["since_launch"] = deliv["created_at_ist"] >= launch_ts

# Merge rider cost & night store flag
deliv = deliv.merge(rider_cost, left_on="hour_ist", right_on="hour", how="left")
deliv = deliv.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")

# Net revenue & unit economics (check exact refund column/sign conventions in your CSV)
deliv["net_revenue"] = cost_cfg["gross_margin_on_goods"] * (deliv["gmv"] - deliv["discount"]) + deliv["delivery_fee"]
deliv["packaging_cost"] = cost_cfg["packaging_cost_per_order"]

# Night store-nights count (since launch, night_enabled stores)
night_deliv = deliv[deliv["since_launch"] & deliv["is_night"]].copy()
night_deliv["order_date_ist"] = night_deliv["created_at_ist"].dt.date
store_nights = (
    stores[stores["night_enabled"] == True][["store_id", "city"]]
    if "night_enabled" in stores.columns
    else stores[["store_id", "city"]]
)
n_dates = night_deliv["order_date_ist"].nunique()
total_store_nights = len(store_nights) * max(n_dates, 1)
night_store_cost_total = total_store_nights * cost_cfg["night_store_cost_per_store_per_night_inr"]

night_orders_per_store_night = night_deliv.groupby(["store_id", "order_date_ist"])["order_id"].transform("count")
deliv["night_store_cost_alloc"] = 0.0
deliv.loc[night_deliv.index, "night_store_cost_alloc"] = (
    cost_cfg["night_store_cost_per_store_per_night_inr"] / night_orders_per_store_night
)
deliv["contrib_margin"] = deliv["net_revenue"] - deliv["rider_cost_per_order"] - deliv["packaging_cost"] - deliv["night_store_cost_alloc"]

# Q1, Q10, Q11
q1 = len(deliv)
q10_exact_dups = int(raw.duplicated().sum())
q10_id_dups = int(raw.duplicated(subset=["order_id"]).sum())
raw_ts = raw["created_at"].astype(str)
q11_utc_raw = int((raw_ts.str.endswith("Z") | raw_ts.str.contains(r"\+00:00$", regex=True)).sum())

# Since-launch delivered slice (Q2-Q9, Q12)
sl = deliv[deliv["since_launch"]].copy()
q2_gmv_by_city = sl.groupby("city_clean")["gmv"].sum().sort_values(ascending=False)
q3_night_share = (sl["is_night"].mean() * 100) if len(sl) else np.nan
q4_aov = sl.groupby("is_night")["gmv"].mean()
q5_ontime = (sl["delivered_minutes"] <= sl["promised_minutes"]).groupby(sl["is_night"]).mean() * 100
q6_margin = sl.groupby("is_night")["contrib_margin"].mean()
q7_worst_city = sl[sl["is_night"]].groupby("city_clean")["contrib_margin"].mean().sort_values().head(1)

night_cust = sl[sl["is_night"]].groupby("customer_id")["order_id"].count()
q8_repeat_rate = ((night_cust >= 2).mean() * 100) if len(night_cust) else np.nan

# Refund rate from all_clean since launch (if negative GMV rows represent refunds)
sl_all = all_clean[pd.to_datetime(all_clean["created_at_ist"], errors="coerce") >= launch_ts].copy()
sl_all["is_night"] = pd.to_datetime(sl_all["created_at_ist"], errors="coerce").dt.hour.between(0, 3)
refund_gmv = sl_all[sl_all["gmv"] < 0].groupby("is_night")["gmv"].sum().abs()
pos_gmv = sl_all[sl_all["gmv"] > 0].groupby("is_night")["gmv"].sum()
q9_refund_rate = (refund_gmv / pos_gmv * 100)

# Q12 experiment lift
sl_exp = sl.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
night_users = sl_exp[sl_exp["is_night"]].groupby(["experiment_group", "customer_id"])["order_id"].count().reset_index(name="night_orders")
q12_lift = night_users.groupby("experiment_group")["night_orders"].mean()

print(f"Q1 Delivered (cleaned): {q1}")
print(f"Q10 Exact dups: {q10_exact_dups} | Dup order_id: {q10_id_dups}")
print(f"Q11 UTC raw check: {q11_utc_raw}")
print("\nQ2 Net/Raw GMV by city:\n", q2_gmv_by_city)
print(f"\nQ3 Night share %: {q3_night_share:.2f}%")
print("\nQ4 AOV (False=Day, True=Night):\n", q4_aov)
print("\nQ5 On-time %:\n", q5_ontime)
print("\nQ6 Margin/order:\n", q6_margin)
print("\nQ7 Most negative night city:\n", q7_worst_city)
print(f"\nQ8 Night repeat rate %: {q8_repeat_rate:.2f}%")
print("\nQ9 Refund rate %:\n", q9_refund_rate)
print("\nQ12 Night orders/user by group:\n", q12_lift)