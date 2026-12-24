import os
import pandas as pd

os.makedirs("outputs", exist_ok=True)

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")   # night delivery launch, IST
START = pd.Timestamp("2026-08-03")             # first day of the data

orders = pd.read_csv("data/orders.csv")
stores = pd.read_csv("data/stores.csv")

log = []   # the waterfall table: step, rows removed, rows left


def note(step, removed, left):
    log.append({"step": step, "rows_removed": removed, "rows_left": left})


raw_rows = len(orders)
note("Raw rows", 0, raw_rows)

# ---------------------------------------------------------------
# STEP 1: count UTC rows (Q11) BEFORE removing anything
# ---------------------------------------------------------------
is_utc = orders["created_at"].str.endswith("Z")
utc_rows = int(is_utc.sum())

# ---------------------------------------------------------------
# STEP 2: one name per city
# ---------------------------------------------------------------
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}

# lower-case and strip spaces first, so capital letters and stray spaces do not matter
key = orders["city"].astype(str).str.strip().str.lower()
clean_city = key.map(city_map)

bad = orders.loc[clean_city.isna(), "city"]
if len(bad) > 0:
    print("These city values were not recognised:")
    print(bad.map(repr).value_counts())
    raise SystemExit("Add them to city_map and run again")

city_rows_fixed = int((clean_city != orders["city"]).sum())
orders["city"] = clean_city
assert sorted(orders["city"].unique()) == ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]

# double check against the store table: the city must match the store's city
store_city = orders["store_id"].map(stores.set_index("store_id")["city"])
print("Rows where city disagrees with the store's city:", int((store_city != orders["city"]).sum()))

# ---------------------------------------------------------------
# STEP 3: one timestamp format, everything in IST
# UTC rows end with Z, so add 5 hours 30 minutes. App rows are already IST.
# ---------------------------------------------------------------
ts = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
ts.loc[is_utc] = (pd.to_datetime(orders.loc[is_utc, "created_at"], format="%Y-%m-%dT%H:%M:%SZ")
                  + pd.Timedelta(hours=5, minutes=30))
ts.loc[~is_utc] = pd.to_datetime(orders.loc[~is_utc, "created_at"], format="%Y-%m-%d %H:%M:%S")
orders["created_ist"] = ts
assert orders["created_ist"].notna().all()
print("Time range after conversion:", orders["created_ist"].min(), "to", orders["created_ist"].max())

# ---------------------------------------------------------------
# STEP 4: remove test orders
# ---------------------------------------------------------------
before = len(orders)
orders = orders[~orders["is_test"]].copy()
test_removed = before - len(orders)
note("Remove test orders", test_removed, len(orders))

# ---------------------------------------------------------------
# STEP 5: remove duplicates (AFTER fixing city and time, so copies now match)
# ---------------------------------------------------------------
dups = orders[orders["order_id"].duplicated(keep=False)]
check = dups.groupby("order_id").agg(
    n=("order_id", "size"),
    times=("created_ist", "nunique"),
    customers=("customer_id", "nunique"),
    gmv=("gmv", "nunique"),
    status=("status", "nunique"),
    city=("city", "nunique"),
)
print("Duplicate groups:", len(check), "| group sizes:", check["n"].unique().tolist())
print("Groups whose copies disagree on time/customer/gmv/status/city:",
      int((check[["times", "customers", "gmv", "status", "city"]] > 1).any(axis=1).sum()))
print("Old method (only fully identical raw rows) would have found:",
      int(pd.read_csv("data/orders.csv").duplicated().sum()))

before = len(orders)
orders = orders.sort_values(["order_id", "source_system"]).drop_duplicates("order_id", keep="first")
orders = orders.reset_index(drop=True)
dup_removed = before - len(orders)
note("Remove duplicate rows", dup_removed, len(orders))
assert orders["order_id"].is_unique

# ---------------------------------------------------------------
# STEP 6: split by status
# ---------------------------------------------------------------
cancelled = orders[orders["status"] == "CANCELLED"]
refunds = orders[orders["status"] == "REFUNDED"].copy()
delivered = orders[orders["status"] == "DELIVERED"].copy()
note("Remove cancelled orders", len(cancelled), len(orders) - len(cancelled))
note("Move refund rows to a separate table", len(refunds), len(delivered))
note("FINAL: delivered orders", 0, len(delivered))


# ---------------------------------------------------------------
# STEP 7: helper columns
# ---------------------------------------------------------------
def add_time_features(df):
    df["date"] = df["created_ist"].dt.normalize()
    df["hour"] = df["created_ist"].dt.hour
    df["is_night"] = df["hour"] < 4                       # 00:00 to 03:59 IST
    df["since_launch"] = df["created_ist"] >= LAUNCH
    df["week_no"] = (df["date"] - START).dt.days // 7 + 1  # week 1 to 16, week 9 = launch
    df["hour_band"] = pd.cut(df["hour"], bins=[0, 4, 8, 12, 16, 20, 24], right=False,
                             labels=["00-04", "04-08", "08-12", "12-16", "16-20", "20-24"])
    return df


delivered = add_time_features(delivered)
refunds = add_time_features(refunds)

# ---------------------------------------------------------------
# STEP 8: link refunds to their original order (id + "-R")
# ---------------------------------------------------------------
print("Refund ids that end with -R:", int(refunds["order_id"].str.endswith("-R").sum()), "of", len(refunds))
refunds["base_id"] = refunds["order_id"].str.replace("-R", "", regex=False)
orig = delivered.set_index("order_id")[["created_ist", "customer_id", "gmv", "is_night", "since_launch", "city"]]
refunds = refunds.merge(orig.add_prefix("orig_"), left_on="base_id", right_index=True, how="left")

linked = refunds["orig_gmv"].notna()
print("Refunds linked to a delivered order:", int(linked.sum()), "| not linked:", int((~linked).sum()))
r = refunds[linked]
print("Same customer as original:", int((r["customer_id"] == r["orig_customer_id"]).sum()), "of", len(r))
print("Refund time minus original time (hours):")
print(((r["created_ist"] - r["orig_created_ist"]).dt.total_seconds() / 3600).describe())
print("Refund amount as a share of original GMV:")
print((-r["gmv"] / r["orig_gmv"]).describe())
print("Night flag: refund row vs original order")
print(pd.crosstab(r["is_night"], r["orig_is_night"]))

# ---------------------------------------------------------------
# STEP 9: sanity checks on the final data, then save
# ---------------------------------------------------------------
assert delivered["order_id"].is_unique
assert (delivered["gmv"] > 0).all()
assert delivered["delivered_minutes"].notna().all()
assert (refunds["gmv"] < 0).all()
assert delivered["hour"].between(0, 23).all()

delivered.to_csv("outputs/orders_clean.csv", index=False)
refunds.to_csv("outputs/refunds_clean.csv", index=False)
waterfall = pd.DataFrame(log)
waterfall.to_csv("outputs/cleaning_waterfall.csv", index=False)

print()
print("=================== M1 WATERFALL ===================")
print(waterfall.to_string(index=False))
print()
print("=================== ISSUES FOUND (M1) ===================")
print("City spellings fixed (rows changed):", city_rows_fixed)
print("Rows with UTC timestamps converted to IST:", utc_rows)
print("Test orders removed:", test_removed)
print("Duplicate rows removed:", dup_removed)
print("Refund rows separated:", len(refunds))
print("Cancelled rows removed:", len(cancelled))
print()
print("=================== ANSWERS ===================")
print("Q1  delivered orders after cleaning:", len(delivered))
print("Q10 duplicate rows removed:", dup_removed)
print("Q11 raw rows with UTC timestamps:", utc_rows)
print()
print("Saved: outputs/orders_clean.csv, outputs/refunds_clean.csv, outputs/cleaning_waterfall.csv")