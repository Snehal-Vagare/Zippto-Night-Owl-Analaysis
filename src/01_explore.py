import json
import pandas as pd

D = "data/"

orders = pd.read_csv(D + "orders.csv")
print("ORDERS SHAPE:", orders.shape)
print("COLUMNS:", orders.columns.tolist())
print()
print(orders.head(5).to_string())
print()
print(orders.dtypes)
print()
print("MISSING VALUES:")
print(orders.isna().sum())
print()
print("fully identical rows:", orders.duplicated().sum())
if "order_id" in orders.columns:
    print("repeated order_id:", orders["order_id"].duplicated().sum())
print()

# show value counts for every column with few distinct values (city, status, source_system, ...)
for col in orders.columns:
    if orders[col].nunique() <= 40:
        print("-----", col)
        print(orders[col].value_counts(dropna=False))
        print()

for name in ["customers", "stores", "riders", "experiment_assignment", "cost_rider_by_hour"]:
    df = pd.read_csv(D + name + ".csv")
    print("=====", name, df.shape)
    print(df.head(3).to_string())
    print()

print("COST SHEET:")
print(json.dumps(json.load(open(D + "cost_sheet.json")), indent=2))