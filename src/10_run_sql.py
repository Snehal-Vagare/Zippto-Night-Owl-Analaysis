import re

import duckdb
import pandas as pd

pd.set_option("display.width", 200)
con = duckdb.connect()


def run_file(path):
    text = open(path, encoding="utf-8").read()
    lines = [line for line in text.splitlines() if not line.strip().startswith("--")]
    for stmt in "\n".join(lines).split(";"):
        if stmt.strip():
            con.execute(stmt)


run_file("sql/00_clean.sql")
print("Cleaning tables built.")
print()

text = open("sql/answers.sql", encoding="utf-8").read()
for block in re.split(r"(?m)^-- @", text)[1:]:
    title, _, body = block.partition("\n")
    body = "\n".join(l for l in body.splitlines() if not l.strip().startswith("--")).strip().rstrip(";")
    print("=====", title)
    print(con.execute(body).fetchdf().to_string(index=False))
    print()

# automatic comparison with the pandas results
checks = [
    ("Q1 delivered orders", "SELECT count(*) FROM orders_d", 316981),
    ("Q10 duplicates removed", "SELECT (SELECT count(*) FROM stage1 WHERE NOT is_test) - (SELECT count(*) FROM dedup)", 3685),
    ("Q11 UTC rows", "SELECT count(*) FROM stage1 WHERE is_utc", 102224),
    ("Orders since launch", "SELECT count(*) FROM orders_f WHERE since_launch", 173726),
    ("Night orders since launch", "SELECT count(*) FROM orders_f WHERE since_launch AND is_night", 29343),
    ("Nights since launch", "SELECT nights FROM params", 56),
    ("Night store cost", "SELECT sum(store_cost) FROM store_cost", 2060800),
]
print("===== CHECK AGAINST THE PANDAS RESULTS")
for name, q, expected in checks:
    got = con.execute(q).fetchone()[0]
    print("OK      " if round(got) == expected else "MISMATCH", name, "| sql:", round(got), "| pandas:", expected)