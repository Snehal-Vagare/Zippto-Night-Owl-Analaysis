import pandas as pd

orders = pd.read_csv("data/orders.csv")
customers = pd.read_csv("data/customers.csv")
launch = pd.Timestamp("2026-09-28")

# ---------- 1. Which rows are UTC? ----------
print("=== 1. TIMESTAMP FORMAT vs source_system ===")
orders["has_Z"] = orders["created_at"].str.endswith("Z")
print(pd.crosstab(orders["source_system"], orders["has_Z"]))
print("rows ending in Z:", orders["has_Z"].sum())
print("created_at text lengths:")
print(orders["created_at"].str.len().value_counts())
print()

# ---------- 2. Convert to IST and sanity check ----------
z = orders["has_Z"]
utc_part = (pd.to_datetime(orders.loc[z, "created_at"], utc=True, format="mixed")
            .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None))
ist_part = pd.to_datetime(orders.loc[~z, "created_at"], format="mixed")
orders["created_ist"] = pd.concat([utc_part, ist_part]).sort_index()

print("=== 2. HOUR OF DAY (IST) FOR ORDERS BEFORE LAUNCH ===")
print("Night delivery did not exist before launch, so hours 0-3 should be near zero.")
pre = orders[orders["created_ist"] < launch]
print(pd.crosstab(pre["created_ist"].dt.hour, [pre["source_system"], pre["has_Z"]]))
print()

# ---------- 3. Refunds ----------
print("=== 3. REFUNDS ===")
print(orders.groupby("status")["gmv"].describe().to_string())
print("rows with negative gmv, by status:")
print(orders[orders["gmv"] < 0].groupby("status").size())
ref = orders[orders["status"] == "REFUNDED"]
rest = orders[orders["status"] != "REFUNDED"]
print("REFUNDED rows whose order_id also appears in a non-refund row:",
      ref["order_id"].isin(rest["order_id"]).sum(), "of", len(ref))
print(ref.head(5).to_string())
print()

# ---------- 4. Duplicates ----------
print("=== 4. ROWS SHARING AN order_id ===")
dup_ids = orders[orders["order_id"].duplicated(keep=False)].sort_values("order_id")
print("rows sharing an order_id:", len(dup_ids))
pattern = dup_ids.groupby("order_id")["status"].apply(lambda s: " + ".join(sorted(s)))
print(pattern.value_counts())
print(dup_ids.head(12).to_string())
print()

# ---------- 5. Test orders ----------
print("=== 5. TEST ORDERS ===")
t = orders[orders["is_test"]]
print(t.head(5).to_string())
unknown = ~orders["customer_id"].isin(customers["customer_id"])
print("orders with customer_id not in customers.csv:", unknown.sum())
print(pd.crosstab(orders["is_test"], unknown))
print()

# ---------- 6. Delivery minutes ----------
print("=== 6. MISSING delivered_minutes BY STATUS ===")
print(pd.crosstab(orders["status"], orders["delivered_minutes"].isna()))