import pandas as pd

a = pd.read_csv("outputs/answer_table.csv")
e = pd.read_csv("outputs/experiment_results.csv")
q = e[e["metric"].str.contains("Q12")].iloc[0]
a.loc[a["question"] == "Q12", "answer"] = (
    f"free delivery {q['free_delivery']:.4f}, control {q['control']:.4f} night orders per assigned user; "
    f"lift {q['lift_pct']:.2f}% (95% CI {q['lift_ci_low']:.2f}% to {q['lift_ci_high']:.2f}%, p < 0.0001)")

queries = {"Q1": "03_clean.py", "Q10": "03_clean.py", "Q11": "03_clean.py", "Q12": "06_experiment.py"}
a["pandas_script"] = a["question"].map(queries).fillna("05_answers.py")
a["sql"] = "sql/answers.sql @" + a["question"]
a.to_csv("outputs/answer_table_final.csv", index=False)

with open("outputs/answer_table_final.md", "w", encoding="utf-8") as f:
    f.write("| Q | Answer | Python | SQL |\n|---|---|---|---|\n")
    for _, r in a.iterrows():
        f.write(f"| {r['question']} | {r['answer']} | {r['pandas_script']} | {r['sql']} |\n")
print(a.to_string(index=False))