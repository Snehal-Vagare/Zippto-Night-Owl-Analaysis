# Zippto Night Owl: is midnight-to-4 AM delivery worth it?

Data analysis of Zippto's night-delivery launch: data cleaning, unit economics,
a free-delivery experiment, a forecast, and a Streamlit dashboard.
**Repo:** https://github.com/Snehal-Vagare/Zippto-Night-Owl-Analaysis
**Live dashboard:** https://zippto-night-owl-snehal.streamlit.app/
**Report (PDF):** report/Zippto_Night_Owl_Report.pdf
**CFO memo (PDF):** report/Zippto_CFO_Memo.pdf 

## Main finding
Night orders lose money (-Rs 21.52 per order vs +Rs 97.17 for day orders), mainly because each
night store costs Rs 2,300 a night and gets about 33 orders when it needs about 47.
Free delivery lifted night orders per user by 14.9% but cut margin per user by 31%, and the lift
faded over the weeks. Recommendation: end free delivery, keep night in Bengaluru and Mumbai,
pause Gurugram and Hyderabad.

## How to reproduce
1. Download and unzip the dataset into a folder named `data/`:
   https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip
2. `pip install pandas duckdb scipy statsmodels matplotlib plotly streamlit`
3. `python src/run_all.py`
4. `streamlit run app/streamlit_app.py`

## Folders
- `src/` numbered Python scripts: cleaning, answers, experiment, scenarios, EDA, forecast, sensitivity
- `sql/` the same 12 answers in SQL (run with DuckDB by `src/10_run_sql.py`)
- `app/` Streamlit dashboard and its data
- `outputs/` every result table, chart and the full log of each script
- `report/` written report and CFO memo