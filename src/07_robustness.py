import pandas as pd
import statsmodels.formula.api as smf

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")


def to_bool(s):
    return s.astype(str).str.lower().eq("true")


orders = pd.read_csv("outputs/orders_clean.csv", parse_dates=["created_ist", "date"])
orders["is_night"] = to_bool(orders["is_night"])
orders["since_launch"] = to_bool(orders["since_launch"])
customers = pd.read_csv("data/customers.csv", parse_dates=["signup_date"])
assign = pd.read_csv("data/experiment_assignment.csv")

city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
customers["city"] = customers["city"].astype(str).str.strip().str.lower().map(city_map)
assert customers["city"].notna().all()

u = assign.merge(customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left")
u["treat"] = (u["experiment_group"].astype(str).str.strip().str.lower() == "free_delivery").astype(int)
u = u.set_index("customer_id")

after = orders[orders["since_launch"]]
night = after[after["is_night"]]
day = after[~after["is_night"]]
before = orders[~orders["since_launch"]]

u["n_night"] = night.groupby("customer_id").size().reindex(u.index, fill_value=0)
u["n_day"] = day.groupby("customer_id").size().reindex(u.index, fill_value=0)
u["pre_orders"] = before.groupby("customer_id").size().reindex(u.index, fill_value=0)
u["tenure_days"] = (LAUNCH - u["signup_date"]).dt.days
u = u.reset_index()

print("tenure_days summary:")
print(u["tenure_days"].describe().round(1).to_string())
print("Correlation of tenure with night orders:", round(u["tenure_days"].corr(u["n_night"]), 4))
print("Correlation of pre-launch orders with night orders:", round(u["pre_orders"].corr(u["n_night"]), 4))

ctrl_mean = u.loc[u["treat"] == 0, "n_night"].mean()
m1 = smf.ols("n_night ~ treat", data=u).fit(cov_type="HC1")
m2 = smf.ols("n_night ~ treat + tenure_days + pre_orders + C(city)", data=u).fit(cov_type="HC1")

print()
print("=========== DOES THE TENURE GAP CHANGE THE RESULT? ===========")
for name, m in [("Simple", m1), ("Adjusted for tenure, pre-launch orders, city", m2)]:
    b = m.params["treat"]
    ci = m.conf_int().loc["treat"]
    print(f"{name}: extra night orders per user {b:.4f} "
          f"(95% CI {ci.iloc[0]:.4f} to {ci.iloc[1]:.4f}), "
          f"lift {b / ctrl_mean * 100:.2f}%, p = {m.pvalues['treat']:.4g}")

print()
print("=========== BONUS: DO NIGHT CUSTOMERS ALSO ORDER MORE IN THE DAY? ===========")
print("(descriptive only, not causal: heavy customers are heavy at every hour)")
u["night_user"] = u["n_night"] >= 1
print(u.groupby("night_user")[["n_day", "pre_orders"]].mean().round(3).to_string())
print("Users in each group:")
print(u["night_user"].value_counts().to_string())