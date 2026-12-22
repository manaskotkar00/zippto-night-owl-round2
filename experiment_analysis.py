import numpy as np
import pandas as pd
from scipy import stats

deliv = pd.read_csv("orders_delivered_clean.csv")
exp = pd.read_csv("experiment_assignment.csv")
customers = pd.read_csv("customers.csv")

deliv["created_at_ist"] = pd.to_datetime(deliv["created_at_ist"], errors="coerce")
launch_ts = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
sl = deliv[deliv["created_at_ist"] >= launch_ts].copy()
sl["hour_ist"] = sl["created_at_ist"].dt.hour
sl["is_night"] = sl["hour_ist"].between(0, 3)
sl["week_ist"] = sl["created_at_ist"].dt.to_period("W-SUN").astype(str)

# 1. Randomization / SRM check
group_counts = exp["experiment_group"].value_counts()
print("Assignment counts:\n", group_counts)
if len(group_counts) == 2:
    chi2, p_srm = stats.chisquare(group_counts.values)
    print(f"SRM chi2={chi2:.4f}, p={p_srm:.4g}")

# City balance across groups
cust_exp = customers.merge(exp, on="customer_id", how="left")
print("\nCity share by group:\n", pd.crosstab(cust_exp["experiment_group"], cust_exp["city"], normalize="index").round(4))

# 2. User-level night orders & GMV
merged = sl.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
night_m = merged[merged["is_night"]]

user_metrics = (
    exp[["customer_id", "experiment_group"]]
    .merge(
        night_m.groupby("customer_id").agg(night_orders=("order_id", "count"), night_gmv=("gmv", "sum")),
        on="customer_id",
        how="left",
    )
    .fillna({"night_orders": 0, "night_gmv": 0.0})
)
user_metrics["converted"] = (user_metrics["night_orders"] > 0).astype(int)

groups = user_metrics["experiment_group"].dropna().unique()
if len(groups) == 2:
    g_a, g_b = groups[0], groups[1]
    a = user_metrics[user_metrics["experiment_group"] == g_a]
    b = user_metrics[user_metrics["experiment_group"] == g_b]

    for col in ["converted", "night_orders", "night_gmv"]:
        t_stat, p_val = stats.ttest_ind(b[col], a[col], equal_var=False)
        diff = b[col].mean() - a[col].mean()
        se = np.sqrt(b[col].var(ddof=1) / len(b) + a[col].var(ddof=1) / len(a))
        ci_low, ci_high = diff - 1.96 * se, diff + 1.96 * se
        lift_pct = (diff / a[col].mean() * 100) if a[col].mean() else np.nan
        print(f"{col}: {g_a}={a[col].mean():.4f}, {g_b}={b[col].mean():.4f}, diff={diff:.4f} (95% CI [{ci_low:.4f}, {ci_high:.4f}]), lift={lift_pct:.2f}%, p={p_val:.4g}")

# 3. Weekly novelty effect (night orders per group)
weekly = night_m.groupby(["week_ist", "experiment_group"])["order_id"].count().unstack(fill_value=0)
print("\nWeekly night orders:\n", weekly)
weekly.to_csv("m4_weekly_experiment.csv")