import json
import os

import pandas as pd


def to_bool(s):
    return s.astype(str).str.lower().eq("true")


os.makedirs("app", exist_ok=True)

orders = pd.read_csv("outputs/orders_clean.csv", parse_dates=["created_ist", "date"])
refunds = pd.read_csv("outputs/refunds_clean.csv")
assign = pd.read_csv("data/experiment_assignment.csv")
rider = pd.read_csv("data/cost_rider_by_hour.csv")
cost = json.load(open("data/cost_sheet.json"))

for col in ["is_night", "since_launch"]:
    orders[col] = to_bool(orders[col])

STORE_NIGHT = cost["night_store_cost_per_store_per_night_inr"]
PACK = cost["packaging_cost_per_order"]

df = orders.merge(rider, on="hour", how="left")
assert df["rider_cost_per_order"].notna().all()
df = df.rename(columns={"rider_cost_per_order": "rider_cost"})

assign["group"] = assign["experiment_group"].astype(str).str.strip().str.lower()
df = df.merge(assign[["customer_id", "group"]], on="customer_id", how="left")
df["group"] = df["group"].fillna("unassigned")

df["net_revenue"] = cost["gross_margin_on_goods"] * (df["gmv"] - df["discount"]) + df["delivery_fee"]
df["on_time"] = (df["delivered_minutes"] <= df["promised_minutes"]).astype(int)

# night store cost: spread each store-night's Rs 2,300 over that store-night's orders
mask = df["since_launch"] & df["is_night"]
n_in_store_night = df[mask].groupby(["store_id", "date"])["order_id"].transform("size")
df["store_cost_alloc"] = 0.0
df.loc[mask, "store_cost_alloc"] = STORE_NIGHT / n_in_store_night

df["margin"] = df["net_revenue"] - df["rider_cost"] - PACK - df["store_cost_alloc"]

# refunds belong to the original order
refund_by_order = -refunds.groupby("base_id")["gmv"].sum()
df["refund_amount"] = df["order_id"].map(refund_by_order).fillna(0.0)

# ---- checks: these must match the earlier answers ----
L = df[df["since_launch"]]
night = L[L["is_night"]]
day = L[~L["is_night"]]
print("Night margin per order (expect -21.52):", round(night["margin"].mean(), 2))
print("Day margin per order (expect 97.17):", round(day["margin"].mean(), 2))
print("Night store cost allocated (expect 2,060,800):", round(night["store_cost_alloc"].sum()))
print("Refund rate night % (expect 2.72):", round(night["refund_amount"].sum() / night["gmv"].sum() * 100, 2))
print("Refund rate day % (expect 1.81):", round(day["refund_amount"].sum() / day["gmv"].sum() * 100, 2))

cols = ["order_id", "customer_id", "store_id", "city", "date", "hour", "hour_band", "week_no",
        "is_night", "since_launch", "group", "gmv", "discount", "delivery_fee", "net_revenue",
        "rider_cost", "store_cost_alloc", "margin", "on_time", "refund_amount"]
out = df[cols].copy()
out["hour_band"] = out["hour_band"].astype(str)
out = out.round(2)
out.to_csv("app/dashboard_orders.csv.gz", index=False)
print("Rows saved:", len(out), "| file size MB:", round(os.path.getsize("app/dashboard_orders.csv.gz") / 1e6, 1))

sizes = assign["group"].value_counts().rename_axis("group").reset_index(name="users")
sizes.to_csv("app/group_sizes.csv", index=False)
print(sizes.to_string(index=False))