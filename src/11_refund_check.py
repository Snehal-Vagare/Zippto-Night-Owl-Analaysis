import pandas as pd


def to_bool(s):
    return s.astype(str).str.lower().eq("true")


orders = pd.read_csv("outputs/orders_clean.csv", parse_dates=["created_ist"])
refunds = pd.read_csv("outputs/refunds_clean.csv", parse_dates=["created_ist", "orig_created_ist"])
for c in ["is_night", "since_launch"]:
    orders[c] = to_bool(orders[c])
for c in ["is_night", "since_launch", "orig_is_night", "orig_since_launch"]:
    refunds[c] = to_bool(refunds[c])
refunds["amount"] = -refunds["gmv"]

hours = (refunds["created_ist"] - refunds["orig_created_ist"]).dt.total_seconds() / 3600
print("Refund time minus original order time (hours):")
print(hours.describe().round(2).to_string())
print("Refunds stamped at exactly the order's time:", int((hours == 0).sum()), "of", len(refunds))
print("Same night/day flag as the original:", int((refunds["is_night"] == refunds["orig_is_night"]).sum()))
print("Same launch flag as the original:", int((refunds["since_launch"] == refunds["orig_since_launch"]).sum()))
print("Refund amount as a share of the original GMV:")
print((refunds["amount"] / refunds["orig_gmv"]).describe().round(3).to_string())

L = orders[orders["since_launch"]]
for label, nflag, lflag in [("BY THE ORIGINAL ORDER (used in the answers)", "orig_is_night", "orig_since_launch"),
                            ("BY THE REFUND ROW'S OWN TIMESTAMP", "is_night", "since_launch")]:
    print()
    print(label)
    r = refunds[refunds[lflag]]
    for name, flag in [("night", True), ("day", False)]:
        amt = r.loc[r[nflag] == flag, "amount"].sum()
        g = L.loc[L["is_night"] == flag, "gmv"].sum()
        print(f"  {name}: refunded Rs {amt:,.0f} of Rs {g:,.0f} GMV = {amt / g * 100:.2f}%")