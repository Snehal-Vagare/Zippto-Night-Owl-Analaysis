import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm

rng = np.random.default_rng(42)
os.makedirs("outputs", exist_ok=True)


def to_bool(s):
    return s.astype(str).str.lower().eq("true")


orders = pd.read_csv("outputs/orders_clean.csv", parse_dates=["date"])
orders["is_night"] = to_bool(orders["is_night"])
orders["since_launch"] = to_bool(orders["since_launch"])
assign = pd.read_csv("data/experiment_assignment.csv")
assign["group"] = assign["experiment_group"].astype(str).str.strip().str.lower()

n = orders[orders["since_launch"] & orders["is_night"]].merge(
    assign[["customer_id", "group"]], on="customer_id", how="left")

DAYS = pd.date_range("2026-09-28", n["date"].max())
assert len(DAYS) == 56, len(DAYS)
FUT = pd.date_range(DAYS[-1] + pd.Timedelta(days=1), periods=28)
print("History:", DAYS[0].date(), "to", DAYS[-1].date(), "| forecast:", FUT[0].date(), "to", FUT[-1].date())


def series(df):
    return df.groupby("date").size().reindex(DAYS, fill_value=0).astype(float)


def design(dates, kind):
    cols = [np.ones(len(dates))]
    if kind in ("dow", "dow+trend"):
        for d in range(1, 7):
            cols.append((np.asarray(dates.dayofweek) == d).astype(float))
    if kind == "dow+trend":
        cols.append(np.asarray((dates - DAYS[0]).days, dtype=float))
    return np.column_stack(cols)


def fit(y, dates, kind):
    return sm.GLM(np.asarray(y), design(dates, kind), family=sm.families.Poisson()).fit()


def mae(actual, pred):
    return float(np.abs(np.asarray(actual) - np.asarray(pred)).mean())


cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
S = {c: series(n[n["city"] == c]) for c in cities}
S["All cities"] = series(n)

# ---------------------------------------------------------------
# 1. HOLD-OUT TEST: train on the first 42 days, predict the last 14
# ---------------------------------------------------------------
KINDS = ["flat", "dow", "dow+trend"]
train, test = DAYS[:42], DAYS[42:]
rows = []
for name, s in S.items():
    ytr, yte = s.loc[train], s.loc[test]
    r = {"series": name,
         "last-7-day mean": mae(yte, np.full(14, ytr.iloc[-7:].mean())),
         "same weekday last week": mae(yte, np.tile(ytr.values[-7:], 2))}
    for k in KINDS:
        r[k] = mae(yte, fit(ytr, train, k).predict(design(test, k)))
    rows.append(r)
hold = pd.DataFrame(rows).set_index("series")
print()
print("=========== HOLD-OUT ERROR (mean absolute error, orders per day, last 14 days) ===========")
print(hold.round(1).to_string())
best = min(KINDS, key=lambda k: hold.loc[cities, k].sum())
print("Model chosen (lowest total error over the four cities):", best)
print("Only 14 days are held out, so this is a rough guide, not proof.")


# ---------------------------------------------------------------
# 2. FORECAST THE NEXT 28 DAYS
# ---------------------------------------------------------------
def simulate(s, kind, draws=4000):
    res = fit(s, DAYS, kind)
    beta = rng.multivariate_normal(res.params, res.cov_params(), size=draws)
    mu = np.exp(design(FUT, kind) @ beta.T)
    return rng.poisson(mu)          # shape (28 days, draws)


def pct(a, q, axis):
    return np.percentile(a, q, axis=axis)


sims = {name: simulate(s, best) for name, s in S.items()}
daily, summary = [], []
stores = {"All cities": 16}
stores.update({c: 4 for c in cities})
for name, sim in sims.items():
    lo95, lo80, med, hi80, hi95 = pct(sim, [2.5, 10, 50, 90, 97.5], 1)
    daily.append(pd.DataFrame({"date": FUT, "series": name, "mean": sim.mean(1),
                               "lo95": lo95, "lo80": lo80, "hi80": hi80, "hi95": hi95}))
    tot = sim.sum(0)
    store_nights = stores[name] * 28
    summary.append({"series": name, "last_28_days_actual": S[name].iloc[-28:].sum(),
                    "forecast_28d_median": np.median(tot), "lo80": pct(tot, 10, 0), "hi80": pct(tot, 90, 0),
                    "lo95": pct(tot, 2.5, 0), "hi95": pct(tot, 97.5, 0),
                    "orders_per_store_night": np.median(tot) / store_nights})
daily = pd.concat(daily)
summary = pd.DataFrame(summary)
daily.to_csv("outputs/forecast_daily.csv", index=False)
summary.to_csv("outputs/forecast_summary.csv", index=False)

print()
print("=========== NIGHT ORDERS: NEXT 28 DAYS (as run, about half the users on free delivery) ===========")
print(summary.round(1).to_string(index=False))
print("Break-even is about 47 orders per store-night when half the users get free delivery.")

# ---------------------------------------------------------------
# 3. SCENARIOS: nobody free / everybody free (scaled from the two groups)
# ---------------------------------------------------------------
N, Nc, Nf = len(assign), (assign["group"] == "control").sum(), (assign["group"] == "free_delivery").sum()
sc = {}
for label, g, size in [("Nobody gets free delivery", "control", Nc), ("Everybody gets free delivery", "free_delivery", Nf)]:
    s = series(n[n["group"] == g])
    sim = simulate(s, best) * (N / size)
    tot = sim.sum(0)
    sc[label] = {"forecast_28d_median": np.median(tot), "lo95": pct(tot, 2.5, 0), "hi95": pct(tot, 97.5, 0),
                 "orders_per_store_night": np.median(tot) / (16 * 28)}
sc_df = pd.DataFrame(sc).T
sc_df.to_csv("outputs/forecast_scenarios.csv")
print()
print("=========== SCENARIOS, ALL CITIES, NEXT 28 DAYS ===========")
print(sc_df.round(1).to_string())
print("Break-even orders per store-night: about 37 if nobody gets free delivery, about 62 if everybody does.")
print("Caution: the free-delivery lift was fading, so a downward trend can push that group's forecast too low.")

# ---------------------------------------------------------------
# 4. CHART
# ---------------------------------------------------------------
fig, axes = plt.subplots(3, 2, figsize=(11, 9), sharex=True)
for ax, name in zip(axes.flat, ["All cities"] + cities):
    d = daily[daily["series"] == name]
    ax.plot(DAYS, S[name].values, color="black", lw=1, label="actual")
    ax.plot(d["date"], d["mean"], color="#C0504D", label="forecast")
    ax.fill_between(d["date"], d["lo95"], d["hi95"], color="#C0504D", alpha=0.15, label="95% interval")
    ax.fill_between(d["date"], d["lo80"], d["hi80"], color="#C0504D", alpha=0.30, label="80% interval")
    ax.set_title(name + ": night orders per day")
axes.flat[0].legend(fontsize=8)
axes.flat[-1].axis("off")
fig.autofmt_xdate()
fig.tight_layout()
fig.savefig("outputs/forecast.png", dpi=150)
print("Saved: outputs/forecast_daily.csv, forecast_summary.csv, forecast_scenarios.csv, forecast.png")