import os
import matplotlib.pyplot as plt
import pandas as pd

os.makedirs("outputs/eda", exist_ok=True)
o = pd.read_csv("outputs/orders_clean.csv", parse_dates=["date", "created_ist"])
o["is_night"] = o["is_night"].astype(str).str.lower().eq("true")
o["since_launch"] = o["since_launch"].astype(str).str.lower().eq("true")

lines = []

# 1. orders per week, night vs day
wk = o.groupby(["week_no", "is_night"]).size().unstack(fill_value=0)
wk.columns = ["day", "night"]
ax = wk.plot(marker="o", title="Delivered orders per week")
ax.axvline(9, color="grey", ls="--")
plt.savefig("outputs/eda/orders_per_week.png", dpi=150, bbox_inches="tight"); plt.close()
lines += ["ORDERS PER WEEK", wk.to_string(), ""]

# 2. orders by hour, before vs since launch
h = o.groupby(["hour", "since_launch"]).size().unstack(fill_value=0)
h.columns = ["before launch (8 weeks)", "since launch (8 weeks)"]
h.plot(kind="bar", figsize=(9, 4), title="Orders by hour of day (IST)")
plt.savefig("outputs/eda/orders_by_hour.png", dpi=150, bbox_inches="tight"); plt.close()
lines += ["ORDERS BY HOUR", h.to_string(), ""]

# 3. order value and delivery time
o["gmv"].plot(kind="hist", bins=60, title="Order value (GMV, Rs)")
plt.savefig("outputs/eda/gmv_hist.png", dpi=150, bbox_inches="tight"); plt.close()
o["delivered_minutes"].plot(kind="hist", bins=24, title="Delivered minutes")
plt.savefig("outputs/eda/delivery_minutes_hist.png", dpi=150, bbox_inches="tight"); plt.close()
lines += ["GMV AND DELIVERY MINUTES", o[["gmv", "delivered_minutes", "promised_minutes", "discount", "delivery_fee"]].describe().round(2).to_string(), ""]

# 4. city mix since launch
L = o[o["since_launch"]]
city = L.groupby(["city", "is_night"]).size().unstack(fill_value=0)
city.columns = ["day", "night"]
city["night_share_%"] = (city["night"] / (city["day"] + city["night"]) * 100).round(2)
lines += ["ORDERS BY CITY SINCE LAUNCH", city.to_string(), ""]

# 5. promo and delivery fee use on night vs day
promo = L.assign(period=L["is_night"].map({True: "night", False: "day"}))
lines += ["DELIVERY FEE BY PERIOD", pd.crosstab(promo["period"], promo["delivery_fee"]).to_string(), ""]

open("outputs/eda_summary.txt", "w").write("\n".join(lines))
print("\n".join(lines))
print("Charts saved in outputs/eda/")