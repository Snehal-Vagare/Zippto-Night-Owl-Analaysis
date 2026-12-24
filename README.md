# Zippto Night Owl: is midnight-to-4 AM delivery worth it?

Data analyst case, India AI Open Round 2. Author: Snehal Vagare (GitHub: Snehal-Vagare).

- Live dashboard: https://zippto-night-owl-snehal.streamlit.app/
- Report + CFO memo (one PDF): [report/Zippto_Night_Owl_Report_with_Memo.pdf](report/Zippto_Night_Owl_Report_with_Memo.pdf)
- Separate copies: [report](report/Zippto_Night_Owl_Report.pdf), [CFO memo](report/Zippto_CFO_Memo.pdf)

## The answer in 5 lines

1. Night delivery loses money today: **Rs -21.52 per order** (day orders earn +Rs 97.17). Total night loss over 8 weeks is about **Rs 6.3 lakh**.
2. The orders are not the problem. A night order earns Rs 48.71 after rider and packaging cost. The **store cost** (Rs 2,300 per night-enabled store per night) is the problem. A store needs about 47 orders a night to cover it, but gets about 33.
3. Free delivery works for habit: night orders per user went up **+14.9%** (95% CI 10.0% to 19.7%, p < 0.0001). But margin per user fell, and the lift fades over the weeks (+36.6% in week 9, close to 0 by week 16).
4. Free delivery does not lift day orders (+0.95%, p = 0.28), so there is no day halo.
5. Recommendation: end free night delivery, keep Bengaluru and Mumbai (check Mumbai again in 8 weeks), pause Gurugram and Hyderabad. About **Rs 7.0 lakh better** than today over 8 weeks, and better in all 9 cost scenarios tested (rider and store cost +/-20%).

## Where each requirement is

| Requirement | Where to look |
|---|---|
| M1 Data quality (issues, rows, fix, before/after) | Report section 2, `src/03_clean.py`, `outputs/cleaning_waterfall.csv`, `sql/00_clean.sql` |
| M2 Unit economics by hour band and city | Report section 4, `src/05_answers.py`, `outputs/m2_by_band.csv`, `outputs/m2_by_city_band.csv` |
| M3 The 12 questions, answers and queries | Report section 5 and appendix, `outputs/answer_table_final.md`, `sql/answers.sql` (blocks `-- @Q1` to `-- @Q12`) |
| M4 Experiment readout | Report section 6, `src/06_experiment.py`, `src/07_robustness.py`, `outputs/experiment_results.csv` |
| M5 Dashboard | Link above, code in `app/streamlit_app.py` |
| M6 One-page CFO memo | First page of the combined PDF, `report/Zippto_CFO_Memo.pdf` |
| M7 AI judgment | Report section 9 |
| Bonus: night users' day orders | Report section 7 |
| Bonus: 4-week night forecast | Report section 8, `src/14_forecast.py`, `outputs/forecast.png` |
| Not built | "Ask the data" chat |

## Data problems found and fixed (M1)

| Problem | Rows | Fix |
|---|---|---|
| Test orders (`is_test`) | 917 | Removed |
| Duplicate orders (same order from `app` and `legacy_pos`) | 3,685 | Removed after fixing time and city, so the pairs match |
| UTC timestamps mixed with IST | 102,224 | Converted to IST (+5:30) |
| City spelling (Bombay, mumbai, etc.) | 102,359 | Mapped to 4 cities |
| Cancelled orders | 8,661 | Removed |
| Refund rows (negative GMV, 6.0 h after the order) | 10,005 | Taken out of delivered orders and counted against the original order |

Raw 340,249 rows, final 316,981 delivered orders.

## How I checked the work

- Every answer was calculated twice: pandas (`src/05_answers.py`) and SQL on DuckDB (`src/10_run_sql.py`). They match.
- The cleaning waterfall adds up from raw to final.
- The dashboard numbers match the answer table.
- Experiment: randomisation was checked (50/50 split, city mix, past orders). Cluster-robust errors were used.
- Cost sensitivity (+/-20% rider, store, volume) is in `src/15_sensitivity.py`.

## How AI was used

I used Claude as a helper. I decided how to run the project, set up VS Code, ran every script and checked the outputs. Claude drafted code and explained steps. Details, and two places where Claude was wrong and I caught it, are in report section 9.

## Reproduce

1. Download the dataset from the case link and unzip it into `data/` (not stored in this repo because it is large).
2. `pip install -r requirements.txt` plus pandas, duckdb, scipy, statsmodels, matplotlib, reportlab if needed.
3. `python src/run_all.py` runs every step and writes results to `outputs/`.
4. `streamlit run app/streamlit_app.py` opens the dashboard locally. It reads `app/dashboard_orders.csv.gz`.

## Folders

- `src/` Python scripts, numbered in the order they run
- `sql/` SQL cleaning and the 12 answers
- `app/` Streamlit dashboard and its data
- `outputs/` result tables, charts and logs
- `report/` report, CFO memo and combined PDF
