# COVID-19: how close did health systems come to capacity?

> **[Open the live dashboard](https://devk-stack.github.io/COVID-hospital-strain/dashboard.html)** · [Excel models](excel/) · [Charts](charts/)

![Key chart](charts/01_peak_strain.png)


## The answer
Hospitals filled about **9 days after case counts rose**, and the most stretched system reached **25% of all beds** at peak. Case data was therefore an actionable early-warning signal, and vaccination cut the hospital burden per case by roughly **51%**.

## Charts

![01 peak strain](charts/01_peak_strain.png)

![02 warning time](charts/02_warning_time.png)

![03 vaccination decoupling](charts/03_vaccination_decoupling.png)

![04 czechia lag example](charts/04_czechia_lag_example.png)

![05 ml forecast](charts/05_ml_forecast.png)

_Interactive dashboard: download `dashboard.html` and open it in any browser (GitHub shows HTML files as code, not as a page)._

## What we found
1. **Strain was concentrated.** Serbia peaked at 25% of total beds; the top four systems exceeded 22%.
2. **There was time to react.** Across 24 countries with a clear signal, a rise in cases preceded a rise in inpatients by a median 9 days (IQR 6-12).
3. **Vaccination changed the maths.** Inpatients per 100 daily cases fell from 88 (<5% vaccinated) to 42 (>50% vaccinated), a 51% drop (median of 23 countries).
4. **Age and bed counts explain little.** Correlation of peak strain with the 65+ share is -0.13 and with beds per 1,000 is -0.22, so wave intensity, not structure, drove strain.
5. **Machine learning adds a modest, real edge.** A gradient-boosting model forecasts inpatients 14 days ahead with an error of 19 per million vs 24 for the naive baseline (21% better), tested on 2022 onwards, data it never saw in training.
6. **Reporting gaps limit planning.** 40 countries published any inpatient data; 32 had enough history and bed counts to analyse.

## What we recommend
- Tie surge-capacity triggers to a case-rate threshold with a 9-day lead.
- Size buffers on wave-peak scenarios, not on bed counts or age alone (correlation with strain -0.22 and -0.13).
- Use vaccine-era ratios, not early-pandemic ratios, in wave scenarios.
- Mandate standard inpatient reporting.
- Pilot a 14-day ML forecast (21% more accurate than the naive baseline) to pre-

> **[Open the live dashboard](https://devk-stack.github.io/COVID-hospital-strain/dashboard.html)** · [Excel models](excel/) · [Charts](charts/)

![Key chart](charts/01_peak_strain.png)position staff.

> **Data note:** Beds are the latest total hospital beds per 1,000 (not COVID-designated beds) and inpatient definitions differ by country, so 'strain' is a relative index, not an exact occupancy rate.

## How we got there
1. Load 429k country-day rows and drop aggregate regions.
2. Build a country-month panel (for pivots) and daily series for the 32 countries with usable inpatient and bed data.
3. Find the lag (0-28 days) that maximizes correlation between cases and inpatients per country.
4. Compute strain = peak inpatients / total beds; compute inpatients per case by vaccination phase.
5. Run the aggregation in SQL (DuckDB, `queries.sql`) directly on the 98 MB file and cross-check it against pandas.
6. Train a gradient-boosting model on pre-2022 data to forecast inpatients 14 days ahead and test it on 2022 onwards against a naive baseline (see `ML_EXPLAINED.md`).
7. Render charts, an interactive dashboard and two Excel workbooks (formula dashboard and native PivotTables).

**Data:** Our World in Data COVID-19 dataset (github.com/owid/covid-19-data); 429,435 country-day records, Jan 2020 - Aug 2024

## What is in this folder
| File | Purpose |
|---|---|
| `analysis.py` | Full pipeline (SQL + pandas + ML) |
| `queries.sql` | SQL: monthly panel and window-function peak load |
| `ML_EXPLAINED.md` | Plain-English guide to the ML model and interview Q&A |
| `dashboard.html` | Interactive executive dashboard |
| `charts/` | Four consulting-style charts |
| `excel/P01_Executive_Dashboard.xlsx` | Formula-driven Excel dashboard |
| `excel/P01_Pivot_Analysis.xlsx` | Native PivotTables on a monthly panel |
| `data/` | Processed tables |

## Reproduce
```bash
pip install pandas matplotlib plotly xlsxwriter duckdb scikit-learn
python analysis.py
```

## Raw data
Download `owid-covid-data.csv` from https://github.com/owid/covid-19-data/tree/master/public/data and save it next to `analysis.py` as `covid.csv` (98 MB, not stored here).
