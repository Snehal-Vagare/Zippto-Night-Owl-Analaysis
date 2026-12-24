import json
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")
FIRST_WEEK = 9


def to_bool(s):
    return s.astype(str).str.lower().eq("true")


# ---------------------------------------------------------------
# LOAD
# ---------------------------------------------------------------
orders = pd.read_csv("outputs/orders_clean.csv", parse_dates=["created_ist", "date"])
orders["is_night"] = to_bool(orders["is_night"])
orders["since_launch"] = to_bool(orders["since_launch"])
customers = pd.read_csv("data/customers.csv", parse_dates=["signup_date"])
assign = pd.read_csv("data/experiment_assignment.csv")
rider = pd.read_csv("data/cost_rider_by_hour.csv")
cost = json.load(open("data/cost_sheet.json"))

city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
clean_city = customers["city"].astype(str).str.strip().str.lower().map(city_map)
if clean_city.isna().any():
    print("Unrecognised customer cities:")
    print(customers.loc[clean_city.isna(), "city"].map(repr).value_counts())
    raise SystemExit("Add them to city_map and run again")
customers["city"] = clean_city

assign["group"] = assign["experiment_group"].astype(str).str.strip().str.lower()
assert set(assign["group"]) == {"free_delivery", "control"}, assign["group"].value_counts()
assert assign["customer_id"].is_unique

users = assign.merge(customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left")
print("Assigned users with no customers row:", int(users["city"].isna().sum()))
users["treat"] = (users["group"] == "free_delivery").astype(int)


# ---------------------------------------------------------------
# HELPER: effect of free delivery = difference in means, with 95% CI and p-value
# (a regression on a 0/1 treatment column gives exactly this)
# cluster = a column to treat as one "person" when rows are orders, because one
# customer can place many orders
# ---------------------------------------------------------------
def effect(df, y, cluster=None):
    cols = [y, "treat"] + ([cluster] if cluster else [])
    d = df[cols].copy()
    model = smf.ols(f"{y} ~ treat", data=d)
    if cluster:
        codes = d[cluster].astype("category").cat.codes.values
        fit = model.fit(cov_type="cluster", cov_kwds={"groups": codes})
    else:
        fit = model.fit(cov_type="HC1")
    b0 = fit.params["Intercept"]
    b1 = fit.params["treat"]
    cov = fit.cov_params()
    v0 = cov.loc["Intercept", "Intercept"]
    v1 = cov.loc["treat", "treat"]
    c01 = cov.loc["Intercept", "treat"]
    ci = fit.conf_int().loc["treat"]
    lift = b1 / b0
    var_lift = v1 / b0 ** 2 + b1 ** 2 * v0 / b0 ** 4 - 2 * b1 * c01 / b0 ** 3
    se_lift = np.sqrt(max(var_lift, 0))
    return {"control": b0, "free_delivery": b0 + b1, "diff": b1,
            "ci_low": ci.iloc[0], "ci_high": ci.iloc[1],
            "lift_pct": lift * 100,
            "lift_ci_low": (lift - 1.96 * se_lift) * 100,
            "lift_ci_high": (lift + 1.96 * se_lift) * 100,
            "p_value": fit.pvalues["treat"]}


# ---------------------------------------------------------------
# ORDERS SINCE LAUNCH WITH MARGIN
# ---------------------------------------------------------------
L = orders[orders["since_launch"]].merge(rider, on="hour", how="left")
L["net_revenue"] = cost["gross_margin_on_goods"] * (L["gmv"] - L["discount"]) + L["delivery_fee"]
L["margin"] = L["net_revenue"] - L["rider_cost_per_order"] - cost["packaging_cost_per_order"]
L = L.merge(users[["customer_id", "treat"]], on="customer_id", how="left")
print("Orders since launch from customers outside the experiment:", int(L["treat"].isna().sum()))
L = L.dropna(subset=["treat"]).copy()
L["treat"] = L["treat"].astype(int)
L["group"] = np.where(L["treat"] == 1, "free_delivery", "control")

night = L[L["is_night"]].copy()
day = L[~L["is_night"]].copy()

# one row per assigned user (users who never ordered count as 0)
u = users.set_index("customer_id")[["treat", "group", "city", "signup_date"]].copy()
u["n_night"] = night.groupby("customer_id").size().reindex(u.index, fill_value=0)
u["n_day"] = day.groupby("customer_id").size().reindex(u.index, fill_value=0)
u["night_margin"] = night.groupby("customer_id")["margin"].sum().reindex(u.index, fill_value=0.0)
u["night_converted"] = (u["n_night"] >= 1).astype(int)
u["any_converted"] = ((u["n_night"] + u["n_day"]) >= 1).astype(int)
pre = orders[~orders["since_launch"]]
u["pre_orders"] = pre.groupby("customer_id").size().reindex(u.index, fill_value=0)
u["tenure_days"] = (LAUNCH - u["signup_date"]).dt.days
u = u.reset_index()

# ---------------------------------------------------------------
# 1. WAS IT RANDOM?
# ---------------------------------------------------------------
n_t = int(u["treat"].sum())
print()
print("=========== 1. RANDOMISATION CHECK ===========")
print("Users: free_delivery", n_t, "| control", len(u) - n_t)
print("50/50 split test p-value:", round(stats.binomtest(n_t, len(u), 0.5).pvalue, 4))
print("City balance (chi-square p-value):",
      round(stats.chi2_contingency(pd.crosstab(u["group"], u["city"]))[1], 4))
print(pd.crosstab(u["group"], u["city"], normalize="index").round(3).to_string())
for col in ["tenure_days", "pre_orders"]:
    r = effect(u, col)
    print(f"{col}: control {r['control']:.3f} | free_delivery {r['free_delivery']:.3f} | p = {r['p_value']:.4f}")
print("Rule: p-values above 0.05 mean the groups look alike before the test.")

# ---------------------------------------------------------------
# 2. DID THE TREATMENT REALLY HAPPEN?
# ---------------------------------------------------------------
print()
print("=========== 2. DELIVERY FEE PAID BY GROUP ===========")
print("Night orders:")
print(pd.crosstab(night["group"], night["delivery_fee"]).to_string())
print("Day orders (should look the same in both groups):")
print(pd.crosstab(day["group"], day["delivery_fee"]).to_string())
print("Promo codes on night orders:")
print(pd.crosstab(night["promo_code"].fillna("none"), night["group"]).to_string())

# ---------------------------------------------------------------
# 3. THE EFFECT
# ---------------------------------------------------------------
results = []


def add(name, df, y, cluster=None):
    r = effect(df, y, cluster)
    r["metric"] = name
    results.append(r)


add("Night conversion (share with 1+ night order)", u, "night_converted")
add("Night orders per assigned user (Q12)", u, "n_night")
add("Day orders per assigned user", u, "n_day")
add("Any order since launch (share)", u, "any_converted")
add("Night AOV (Rs per night order)", night, "gmv", cluster="customer_id")
add("Night delivery fee per night order (Rs)", night, "delivery_fee", cluster="customer_id")
add("Night margin per order, before store cost (Rs)", night, "margin", cluster="customer_id")
add("Night margin per assigned user, before store cost (Rs)", u, "night_margin")

cols = ["metric", "control", "free_delivery", "diff", "ci_low", "ci_high",
        "lift_pct", "lift_ci_low", "lift_ci_high", "p_value"]
res = pd.DataFrame(results)[cols]
print()
print("=========== 3. EFFECT OF FREE DELIVERY (since launch) ===========")
print(res.round(4).to_string(index=False))
res.to_csv("outputs/experiment_results.csv", index=False)

q = res[res["metric"].str.contains("Q12")].iloc[0]
print()
print(f"Q12 -> night orders per assigned user: free_delivery {q['free_delivery']:.4f}, "
      f"control {q['control']:.4f}, lift {q['lift_pct']:.2f}% "
      f"(95% CI {q['lift_ci_low']:.2f}% to {q['lift_ci_high']:.2f}%, p = {q['p_value']:.4f})")
print("Note: the fixed night store cost is the same for both groups, so the margin gap "
      "before store cost is also the gap after it.")

# ---------------------------------------------------------------
# 4. NOVELTY EFFECT: does the lift fade week by week?
# ---------------------------------------------------------------
weeks = list(range(FIRST_WEEK, 17))
sizes = u["group"].value_counts()
wk = night.groupby(["week_no", "group"]).size().unstack(fill_value=0).reindex(weeks, fill_value=0)
per_user = wk / sizes
per_user["lift_pct"] = (per_user["free_delivery"] / per_user["control"] - 1) * 100
print()
print("=========== 4. NIGHT ORDERS PER ASSIGNED USER, BY WEEK ===========")
print(per_user.round(4).to_string())
per_user.to_csv("outputs/experiment_weekly.csv")

idx = pd.MultiIndex.from_product([u["customer_id"], weeks], names=["customer_id", "week_no"])
panel = (night.groupby(["customer_id", "week_no"]).size()
         .reindex(idx, fill_value=0).rename("n_night").reset_index())
panel = panel.merge(u[["customer_id", "treat"]], on="customer_id")
panel["wk"] = panel["week_no"] - FIRST_WEEK
codes = panel["customer_id"].astype("category").cat.codes.values
fit = smf.ols("n_night ~ treat * wk", data=panel).fit(cov_type="cluster", cov_kwds={"groups": codes})
ci = fit.conf_int()
print()
print("Effect in the first launch week (extra night orders per user):",
      round(fit.params["treat"], 5), "| p =", round(fit.pvalues["treat"], 4))
print("Change in the effect per week:", round(fit.params["treat:wk"], 5),
      "| 95% CI", [round(x, 5) for x in ci.loc["treat:wk"].tolist()],
      "| p =", round(fit.pvalues["treat:wk"], 4))
print("A negative change with a small p-value means the lift fades over time (novelty effect).")
for name, rng in [("weeks 9-12", range(9, 13)), ("weeks 13-16", range(13, 17))]:
    m = panel[panel["week_no"].isin(list(rng))].groupby("treat")["n_night"].mean()
    print(f"{name}: control {m[0]:.4f} | free_delivery {m[1]:.4f} | lift {(m[1] / m[0] - 1) * 100:.2f}%")

# ---------------------------------------------------------------
# 5. BY CITY
# ---------------------------------------------------------------
print()
print("=========== 5. BY CITY ===========")
c1 = u.groupby(["city", "group"])["n_night"].mean().unstack()
c1["lift_pct"] = (c1["free_delivery"] / c1["control"] - 1) * 100
print("Night orders per assigned user:")
print(c1.round(4).to_string())
c2 = u.groupby(["city", "group"])["night_margin"].mean().unstack()
c2["diff"] = c2["free_delivery"] - c2["control"]
print("Night margin per assigned user before store cost (Rs):")
print(c2.round(3).to_string())
print()
print("Saved: outputs/experiment_results.csv, outputs/experiment_weekly.csv")