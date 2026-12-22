import pandas as pd

orders = pd.read_csv("orders.csv")
raw_rows = len(orders)

print("source_system counts:\n", orders["source_system"].value_counts(dropna=False))
print("\nSample created_at:\n", orders["created_at"].head(10).tolist())
print("\nSample gmv min/max & negative count:", orders["gmv"].min(), orders["gmv"].max(), (orders["gmv"] < 0).sum())
print("is_test value counts:\n", orders["is_test"].value_counts(dropna=False))

# 1. Exact duplicates
df = orders.copy()
exact_dups = df.duplicated().sum()
df = df.drop_duplicates()
after_exact = len(df)

# 2. Duplicate order_id (keep first after sorting by created_at if present)
id_dups = df.duplicated(subset=["order_id"]).sum()
df = df.drop_duplicates(subset=["order_id"], keep="first")
after_id_dups = len(df)

# 3. City normalization
city_map = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}
city_clean = df["city"].astype(str).str.strip().str.lower().map(city_map).fillna(df["city"].astype(str).str.strip())
city_changed = (city_clean != df["city"]).sum()
df["city_clean"] = city_clean

# 4. Test orders
test_mask = df["is_test"].astype(str).str.lower().isin(["1", "true", "yes", "t", "y"])
test_count = int(test_mask.sum())
df_no_test = df[~test_mask].copy()

# 5. Timestamp UTC vs IST check (adjust condition if created_at has 'Z', '+00:00', or source_system flag)
ts_str = df_no_test["created_at"].astype(str)
utc_mask = ts_str.str.endswith("Z") | ts_str.str.contains(r"\+00:00$", regex=True)
utc_count = int(utc_mask.sum())

ts_parsed = pd.to_datetime(df_no_test["created_at"], errors="coerce")
ist_dt = pd.Series(pd.NaT, index=df_no_test.index)

if ts_parsed.dt.tz is not None:
    ist_dt = ts_parsed.dt.tz_convert("Asia/Kolkata")
else:
    ist_dt.loc[utc_mask] = pd.to_datetime(df_no_test.loc[utc_mask, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata")
    ist_dt.loc[~utc_mask] = pd.to_datetime(df_no_test.loc[~utc_mask, "created_at"]).dt.tz_localize("Asia/Kolkata", ambiguous="NaT", nonexistent="shift_forward")

df_no_test["created_at_ist"] = ist_dt
df_no_test["hour_ist"] = df_no_test["created_at_ist"].dt.hour
df_no_test["is_night_ist"] = df_no_test["hour_ist"].between(0, 3)

# 6. Refunds & delivered orders
refund_rows = int((df_no_test["status"] == "REFUNDED").sum() + (df_no_test["gmv"] < 0).sum())
delivered_df = df_no_test[df_no_test["status"] == "DELIVERED"].copy()

m1_log = pd.DataFrame([
    {"issue": "Exact duplicate rows", "rows_affected": exact_dups, "rows_remaining": after_exact, "fix": "Drop exact duplicates"},
    {"issue": "Duplicate order_id (partial)", "rows_affected": id_dups, "rows_remaining": after_id_dups, "fix": "Keep first occurrence per order_id"},
    {"issue": "City spelling/casing/whitespace", "rows_affected": int(city_changed), "rows_remaining": after_id_dups, "fix": "Standardize to canonical city names"},
    {"issue": "Test orders (is_test)", "rows_affected": test_count, "rows_remaining": len(df_no_test), "fix": "Exclude test orders"},
    {"issue": "UTC timestamps (detected)", "rows_affected": utc_count, "rows_remaining": len(df_no_test), "fix": "Convert UTC -> Asia/Kolkata (IST)"},
    {"issue": "Delivered orders (after cleaning)", "rows_affected": len(df_no_test) - len(delivered_df), "rows_remaining": len(delivered_df), "fix": "Filter status == DELIVERED for Q1-Q12"},
])

print("\n=== M1 LOG ===")
print(m1_log.to_string(index=False))
print(f"\nRaw rows: {raw_rows} | Refunded/negative check: {refund_rows} | Delivered rows: {len(delivered_df)}")

m1_log.to_csv("m1_data_quality_log.csv", index=False)
df_no_test.to_csv("orders_cleaned_all_status.csv", index=False)
delivered_df.to_csv("orders_delivered_clean.csv", index=False)