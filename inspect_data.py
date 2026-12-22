import json
import os
import pandas as pd

base = "."
print("Files:", sorted(os.listdir(base)))

for name in [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_rider_by_hour.csv",
]:
    path = os.path.join(base, name)
    if os.path.exists(path):
        df = pd.read_csv(path)
        print(f"\n=== {name} === shape={df.shape}")
        print("cols:", list(df.columns))
        print("nulls:", df.isnull().sum().to_dict())

cost_path = os.path.join(base, "cost_sheet.json")
if os.path.exists(cost_path):
    with open(cost_path, "r", encoding="utf-8") as f:
        print("\n=== cost_sheet.json ===")
        print(json.dumps(json.load(f), indent=2)[:1500])

orders = pd.read_csv(os.path.join(base, "orders.csv"))
print("\norders exact duplicates:", orders.duplicated().sum())
if "order_id" in orders.columns:
    print("orders duplicate order_id:", orders.duplicated(subset=["order_id"]).sum())

for col in orders.columns:
    low = col.lower()
    if "city" in low or "status" in low or "time" in low or "date" in low or "tz" in low:
        print(f"\nSample unique {col}:", orders[col].dropna().unique()[:15])