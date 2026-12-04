-- name: monthly_panel
-- Country-month panel from 429k daily rows (feeds the PivotTables)
WITH d AS (
  SELECT continent, location, date, new_cases_smoothed_per_million AS cases, new_deaths_smoothed_per_million AS deaths, population,
         -- carry the last reported vaccination rate forward; 0 before the first report
         coalesce(last_value(people_fully_vaccinated_per_hundred IGNORE NULLS) OVER (PARTITION BY location ORDER BY date), 0) AS vax
  FROM read_csv('{raw}', sample_size=-1, header=true)
  WHERE iso_code NOT LIKE 'OWID%' AND continent IS NOT NULL
)
SELECT continent, location, year(date) AS year, strftime(date, '%Y-%m') AS month,
       round(avg(cases), 2) AS cases_pm, round(avg(deaths), 2) AS deaths_pm,
       round(max(vax), 2) AS vax_pct, any_value(population) AS population
FROM d
GROUP BY ALL
ORDER BY continent, location, month;

-- name: peak_hospital_load
-- Peak 7-day average COVID inpatients per million for each country (window function)
WITH d AS (
  SELECT location, date, hosp_patients_per_million AS h,
         avg(hosp_patients_per_million) OVER (PARTITION BY location ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS h7
  FROM read_csv('{raw}', sample_size=-1, header=true)
  WHERE iso_code NOT LIKE 'OWID%' AND hosp_patients_per_million IS NOT NULL
)
SELECT location, max(h7) AS peak_h7, count(*) AS reporting_days
FROM d GROUP BY location HAVING count(*) >= 300 ORDER BY peak_h7 DESC;
