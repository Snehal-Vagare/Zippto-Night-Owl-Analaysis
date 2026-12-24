import json
import pandas as pd

LAUNCH = pd.Timestamp("2026-09-28")


def to_bool(s):
    return s.astype(str).str.lower().eq("true")


orders = pd.read_csv("outputs/orders_clean.csv", parse_dates=["created_ist", "date"])
orders["is_night"] = to_bool(orders["is_night"])
orders["since_launch"] = to_bool(orders["since_launch"])
customers = pd.read_csv("data/customers.csv")
assign = pd.read_csv("data/experiment_assignment.csv")
stores = pd.read_csv("data/stores.csv")
stores["night_enabled"] = to_bool(stores["night_enabled"])
rider = pd.read_csv("data/cost_rider_by_hour.csv")
cost = json.load(open("data/cost_sheet.json"))

city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
customers["city"] = customers["city"].astype(str).str.strip().str.lower().map(city_map)
assert customers["city"].notna().all()

u = assign.merge(customers[["customer_id", "city"]], on="customer_id", how="left")
u["group"] = u["experiment_group"].astype(str).str.strip().str.lower()
users_n = u.groupby(["city", "group"]).size()

night = orders[orders["since_launch"] & orders["is_night"]].merge(rider, on="hour", how="left")
night["net_revenue"] = cost["gross_margin_on_goods"] * (night["gmv"] - night["discount"]) + night["delivery_fee"]
night["margin"] = night["net_revenue"] - night["rider_cost_per_order"] - cost["packaging_cost_per_order"]
night = night.merge(u[["customer_id", "city", "group"]].rename(columns={"city": "ccity"}),
                    on="customer_id", how="left")
assert night["group"].notna().all()
print("Night orders where the store city differs from the customer's city:",
      int((night["city"] != night["ccity"]).sum()))

g = night.groupby(["ccity", "group"]).agg(orders=("order_id", "size"), margin=("margin", "sum"))

n_nights = (orders["date"].max() - LAUNCH).days + 1
STORE_NIGHT = cost["night_store_cost_per_store_per_night_inr"]

rows = []
for city in sorted(u["city"].unique()):
    n_users = int((u["city"] == city).sum())
    n_stores = int(((stores["city"] == city) & stores["night_enabled"]).sum())
    store_cost = n_stores * n_nights * STORE_NIGHT
    scenarios = [("1 as run (about half free)", None),
                 ("2 nobody gets free delivery", "control"),
                 ("3 everybody gets free delivery", "free_delivery")]
    for name, grp in scenarios:
        if grp is None:
            o = float(g.loc[city, "orders"].sum())
            m = float(g.loc[city, "margin"].sum())
        else:
            o = n_users * g.loc[(city, grp), "orders"] / users_n[(city, grp)]
            m = o * g.loc[(city, grp), "margin"] / g.loc[(city, grp), "orders"]
        rows.append({
            "city": city, "scenario": name,
            "night_orders": o, "margin_before_store": m, "store_cost": store_cost,
            "profit": m - store_cost,
            "margin_per_order": (m - store_cost) / o,
            "orders_per_store_night": o / (n_stores * n_nights),
            "breakeven_orders_per_store_night": STORE_NIGHT / (m / o),
        })

res = pd.DataFrame(rows)
res.to_csv("outputs/scenarios_by_city.csv", index=False)

print()
print("=========== NIGHT PROFIT BY CITY AND SCENARIO (since launch, Rs) ===========")
print(res.round(1).to_string(index=False))

total = res.groupby("scenario")[["night_orders", "margin_before_store", "store_cost", "profit"]].sum()
total["margin_per_order"] = total["profit"] / total["night_orders"]
print()
print("=========== ALL FOUR CITIES TOGETHER ===========")
print(total.round(1).to_string())
print()
print("Saved: outputs/scenarios_by_city.csv")