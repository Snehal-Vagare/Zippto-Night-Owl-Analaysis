import json

import pandas as pd


def to_bool(s):
    return s.astype(str).str.lower().eq("true")


orders = pd.read_csv("outputs/orders_clean.csv", parse_dates=["date"])
orders["is_night"] = to_bool(orders["is_night"])
orders["since_launch"] = to_bool(orders["since_launch"])
customers = pd.read_csv("data/customers.csv")
assign = pd.read_csv("data/experiment_assignment.csv")
rider = pd.read_csv("data/cost_rider_by_hour.csv")
cost = json.load(open("data/cost_sheet.json"))

city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
customers["city"] = customers["city"].astype(str).str.strip().str.lower().map(city_map)
u = assign.merge(customers[["customer_id", "city"]], on="customer_id")
u["group"] = u["experiment_group"].astype(str).str.strip().str.lower()

PACK = cost["packaging_cost_per_order"]
STORE = cost["night_store_cost_per_store_per_night_inr"]
NIGHTS, STORES_PER_CITY = 56, 4
cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

night = orders[orders["since_launch"] & orders["is_night"]].merge(rider, on="hour", how="left")
night["rev"] = cost["gross_margin_on_goods"] * (night["gmv"] - night["discount"]) + night["delivery_fee"]
night = night.merge(u[["customer_id", "group"]], on="customer_id")


def agg(d):
    return d.groupby("city").agg(orders=("order_id", "size"), rev=("rev", "sum"),
                                 rider=("rider_cost_per_order", "sum"))


as_run = agg(night)
ctrl = agg(night[night["group"] == "control"])
scale = u.groupby("city").size() / u[u["group"] == "control"].groupby("city").size()
nofree = ctrl.mul(scale, axis=0)          # control behaviour scaled to all customers in the city


def profit(r, rider_mult=1.0, store_mult=1.0, vol=1.0):
    return vol * (r["rev"] - rider_mult * r["rider"] - PACK * r["orders"]) - STORES_PER_CITY * NIGHTS * STORE * store_mult


rows = []
for rm in (0.8, 1.0, 1.2):
    for sm in (0.8, 1.0, 1.2):
        rec = {"rider_cost": f"x{rm}", "store_cost": f"x{sm}"}
        for c in cities:
            rec[c] = profit(nofree.loc[c], rm, sm)
        rec["plan (Bengaluru+Mumbai)"] = rec["Bengaluru"] + rec["Mumbai"]
        rec["all four, nobody free"] = sum(rec[c] for c in cities)
        rec["as run (all four)"] = sum(profit(as_run.loc[c], rm, sm) for c in cities)
        rec["plan better than as run by"] = rec["plan (Bengaluru+Mumbai)"] - rec["as run (all four)"]
        rows.append(rec)
res = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print("=========== NIGHT PROFIT SINCE LAUNCH (Rs), nobody on free delivery, by cost assumption ===========")
print(res.round(0).to_string(index=False))

print()
print("=========== VOLUME SENSITIVITY (base costs), profit by city, nobody free ===========")
vol_rows = []
for v in (0.8, 0.9, 1.0, 1.1, 1.2):
    rec = {"night volume": f"x{v}"}
    for c in cities:
        rec[c] = profit(nofree.loc[c], 1.0, 1.0, v)
    vol_rows.append(rec)
print(pd.DataFrame(vol_rows).round(0).to_string(index=False))

res.to_csv("outputs/sensitivity_costs.csv", index=False)
pd.DataFrame(vol_rows).to_csv("outputs/sensitivity_volume.csv", index=False)
print()
print("Saved: outputs/sensitivity_costs.csv, outputs/sensitivity_volume.csv")