import pandas as pd

o = pd.read_csv("data/orders.csv")
d = o[o["order_id"].duplicated(keep="first")]
print("repeated order_id rows:", len(d))
print("  of which test orders:", int(d["is_test"].sum()))
print("  of which real orders:", int((~d["is_test"]).sum()))