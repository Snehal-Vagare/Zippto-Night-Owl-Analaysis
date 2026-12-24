import subprocess
import sys

steps = [
    "src/03_clean.py",
    "src/05_answers.py",
    "src/06_experiment.py",
    "src/07_robustness.py",
    "src/08_scenarios.py",
    "src/09_dashboard_data.py",
    "src/10_run_sql.py",
    "src/11_refund_check.py",
    "src/12_eda.py",
    "src/13_answer_table.py",
    "src/14_forecast.py",
    "src/15_sensitivity.py",
]

for step in steps:
    print("Running", step, "...")
    result = subprocess.run([sys.executable, step], capture_output=True, text=True)
    name = step.split("/")[-1].replace(".py", "")
    open(f"outputs/log_{name}.txt", "w", encoding="utf-8").write(result.stdout + result.stderr)
    if result.returncode != 0:
        print("FAILED:", step)
        print(result.stderr[-1500:])
        sys.exit(1)

print("All steps finished. Logs are in outputs/")