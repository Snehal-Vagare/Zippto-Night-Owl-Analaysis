import json
import pandas as pd

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")


def to_bool(s):
    return s.astype(str).str.lower().eq("true")


# ---------------------------------------------------------------
# LOAD THE CLEAN DATA
# ---------------------------------------------------------------
orders = pd.read_csv("outputs/orders_clean.csv", parse_dates=["created_ist", "date"])
refunds = pd.read_csv("outputs/refunds_clean.csv", parse_dates=["created_ist", "date"])
stores = pd.read_csv("data/stores.csv")
rider = pd.read_csv("data/cost_rider_by_hour.csv")
cost = json.load(open("data/cost_sheet.json"))
waterfall = pd.read_csv("outputs/cleaning_waterfall.csv")

for col in ["is_night", "since_launch"]:
    orders[col] = to_bool(orders[col])
    refunds[col] = to_bool(refunds[col])
stores["night_enabled"] = to_bool(stores["night_enabled"])

MARGIN_RATE = cost["gross_margin_on_goods"]
PACK = cost["packaging_cost_per_order"]
STORE_NIGHT = cost["night_store_cost_per_store_per_night_inr"]

# refunds take the night/day and launch flags of the ORIGINAL order
print("Refunds with no matching original order:", int(refunds["orig_gmv"].isna().sum()))
refunds["r_night"] = to_bool(refunds["orig_is_night"].fillna(refunds["is_night"]))
refunds["r_launch"] = to_bool(refunds["orig_since_launch"].fillna(refunds["since_launch"]))
refunds["r_city"] = refunds["orig_city"].fillna(refunds["city"])
refunds["refund_amount"] = -refunds["gmv"]

# ---------------------------------------------------------------
# ORDERS SINCE LAUNCH, WITH COSTS
# ---------------------------------------------------------------
L = orders[orders["since_launch"]].copy()
L = L.merge(rider, on="hour", how="left")
assert L["rider_cost_per_order"].notna().all()

L["net_revenue"] = MARGIN_RATE * (L["gmv"] - L["discount"]) + L["delivery_fee"]
L["margin_before_store"] = L["net_revenue"] - L["rider_cost_per_order"] - PACK

night = L[L["is_night"]]
day = L[~L["is_night"]]

# ---------------------------------------------------------------
# NIGHT STORE COST (includes store-nights with no orders)
# ---------------------------------------------------------------
night_stores = stores[stores["night_enabled"]]
n_nights = (L["date"].max() - LAUNCH.normalize()).days + 1
store_cost_city = (night_stores.groupby("city").size() * n_nights * STORE_NIGHT)
total_store_cost = float(store_cost_city.sum())
total_store_nights = len(night_stores) * n_nights
store_nights_with_orders = len(night.groupby(["store_id", "date"]))

print()
print("=========== CHECKS ===========")
print("Orders since launch:", len(L), "| first day:", L["date"].min().date(), "| last day:", L["date"].max().date())
print("Nights since launch:", n_nights, "(expect 56)")
print("Night-enabled stores:", len(night_stores), "of", len(stores))
print("Night orders at stores that are NOT night-enabled:",
      int((~night["store_id"].isin(night_stores["store_id"])).sum()))
print("Store-nights:", total_store_nights, "| with at least one order:", store_nights_with_orders,
      "| EMPTY:", total_store_nights - store_nights_with_orders)
print("Total night store cost: Rs", f"{total_store_cost:,.0f}")

# ---------------------------------------------------------------
# THE ANSWERS
# ---------------------------------------------------------------
answers = []


def add(q, text):
    answers.append({"question": q, "answer": text})
    print(q, "->", text)


print()
print("=========== ANSWERS ===========")

raw_utc = int(pd.read_csv("data/orders.csv", usecols=["created_at"])["created_at"].str.endswith("Z").sum())
dup_row = waterfall[waterfall["step"] == "Remove duplicate rows"].iloc[0]["rows_removed"]
add("Q1", f"{len(orders):,} delivered orders after cleaning")

# Q2 net GMV by city since launch
gross_city = L.groupby("city")["gmv"].sum()
refund_city = refunds[refunds["r_launch"]].groupby("r_city")["refund_amount"].sum()
q2 = pd.DataFrame({"gmv": gross_city, "refunds": refund_city}).fillna(0)
q2["net_gmv"] = q2["gmv"] - q2["refunds"]
q2 = q2.sort_values("net_gmv", ascending=False)
add("Q2", "; ".join(f"{i + 1}. {c} Rs {v:,.0f}" for i, (c, v) in enumerate(q2["net_gmv"].items())))
print(q2.round(0).to_string())

# Q3 night share
add("Q3", f"{len(night) / len(L) * 100:.2f}% of orders since launch are night orders "
          f"({len(night):,} of {len(L):,})")

# Q4 average order value
add("Q4", f"night AOV Rs {night['gmv'].mean():.2f}; day AOV Rs {day['gmv'].mean():.2f}")

# Q5 on-time %
on_night = (night["delivered_minutes"] <= night["promised_minutes"]).mean() * 100
on_day = (day["delivered_minutes"] <= day["promised_minutes"]).mean() * 100
add("Q5", f"on-time night {on_night:.2f}%; day {on_day:.2f}%")

# Q6 contribution margin per order
night_margin_total = night["margin_before_store"].sum() - total_store_cost
q6_night = night_margin_total / len(night)
q6_day = day["margin_before_store"].mean()
add("Q6", f"margin per order: night Rs {q6_night:.2f}; day Rs {q6_day:.2f}")

print()
print("--- Margin build-up per order (Rs) ---")
build = pd.DataFrame({
    "night": [night["gmv"].mean(), night["net_revenue"].mean(), night["rider_cost_per_order"].mean(),
              PACK, total_store_cost / len(night), q6_night],
    "day": [day["gmv"].mean(), day["net_revenue"].mean(), day["rider_cost_per_order"].mean(),
            PACK, 0.0, q6_day],
}, index=["GMV", "Net revenue", "Rider cost", "Packaging", "Night store cost", "Contribution margin"])
print(build.round(2).to_string())

# Q7 city with the most negative night margin per order
nc = night.groupby("city").agg(orders=("order_id", "size"),
                               margin_before_store=("margin_before_store", "sum"))
nc["store_cost"] = store_cost_city
nc["store_cost"] = nc["store_cost"].fillna(0)
nc["margin_per_order"] = (nc["margin_before_store"] - nc["store_cost"]) / nc["orders"]
worst = nc["margin_per_order"].idxmin()
add("Q7", f"{worst} (Rs {nc.loc[worst, 'margin_per_order']:.2f} per night order)")
print(nc.round(2).to_string())

# Q8 night repeat rate
n_by_cust = night.groupby("customer_id").size()
rate = (n_by_cust >= 2).mean() * 100
total_by_cust = L.groupby("customer_id").size()
alt = (total_by_cust[n_by_cust.index] >= 2).mean() * 100
add("Q8", f"{rate:.2f}% of {len(n_by_cust):,} night customers placed 2+ night orders "
          f"(alternative reading, 2+ orders of any hour: {alt:.2f}%)")

# Q9 refund rate
def refund_rate(is_night_flag, gmv_total):
    r = refunds[refunds["r_launch"] & (refunds["r_night"] == is_night_flag)]["refund_amount"].sum()
    return r / gmv_total * 100


add("Q9", f"refund rate night {refund_rate(True, night['gmv'].sum()):.2f}%; "
          f"day {refund_rate(False, day['gmv'].sum()):.2f}%")

add("Q10", f"{int(dup_row):,} duplicate rows removed from real orders (raw file has 3,702 repeated "
           f"order_ids; 17 were copies of test orders)")
add("Q11", f"{raw_utc:,} raw rows have UTC timestamps")
add("Q12", "see the experiment script (next step)")

pd.DataFrame(answers).to_csv("outputs/answer_table.csv", index=False)

# ---------------------------------------------------------------
# M2: MARGIN BY HOUR BAND AND CITY (since launch)
# ---------------------------------------------------------------
band = L.groupby("hour_band").agg(orders=("order_id", "size"), gmv=("gmv", "sum"),
                                  aov=("gmv", "mean"), net_revenue=("net_revenue", "sum"),
                                  margin_before_store=("margin_before_store", "sum"))
band["store_cost"] = 0.0
band.loc["00-04", "store_cost"] = total_store_cost
band["margin_per_order"] = (band["margin_before_store"] - band["store_cost"]) / band["orders"]

cb = L.groupby(["city", "hour_band"]).agg(orders=("order_id", "size"),
                                          margin_before_store=("margin_before_store", "sum")).reset_index()
cb["store_cost"] = cb["city"].map(store_cost_city).where(cb["hour_band"] == "00-04", 0.0)
cb["margin_per_order"] = (cb["margin_before_store"] - cb["store_cost"]) / cb["orders"]

print()
print("=========== M2: MARGIN PER ORDER BY HOUR BAND ===========")
print(band.round(2).to_string())
print()
print("=========== M2: MARGIN PER ORDER BY CITY AND HOUR BAND ===========")
print(cb.pivot(index="city", columns="hour_band", values="margin_per_order").round(1).to_string())

band.to_csv("outputs/m2_by_band.csv")
cb.to_csv("outputs/m2_by_city_band.csv", index=False)

# ---------------------------------------------------------------
# BREAK-EVEN: how many orders does a night store-night need?
# ---------------------------------------------------------------
m = night["margin_before_store"].mean()
print()
print("=========== BREAK-EVEN ===========")
print(f"Margin per night order before store cost: Rs {m:.2f}")
print(f"Orders per store-night actually received: {len(night) / total_store_nights:.1f}")
if m > 0:
    print(f"Orders per store-night needed to cover Rs {STORE_NIGHT:,.0f}: {STORE_NIGHT / m:.1f}")
else:
    print("Each night order loses money even before the store cost.")

print()
print("Saved: outputs/answer_table.csv, m2_by_band.csv, m2_by_city_band.csv")