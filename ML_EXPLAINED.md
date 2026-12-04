# The machine-learning part, in plain English

## What question does the model answer?
"If I know today's COVID cases and hospital patients, how many patients will be in hospital **14 days from now**?"
Hospital planners need this to decide, two weeks ahead, how many staff and beds to line up.

## What is the model?
A **gradient-boosting regressor** (scikit-learn `HistGradientBoostingRegressor`). Think of it as many small decision trees voting together. Each new tree is trained to fix the mistakes of the previous ones. It learns rules such as "if inpatients are rising fast and cases a week ago were high, expect more patients."

## What goes in (the "features")
Today's inpatients, today's cases, cases 7 and 14 days ago, the change in inpatients over the past week, and the vaccination rate.

## How do we know it is any good?
1. **Split by time, not at random.** The model learns from data before 2022 and is tested on 2022 onwards. This mimics real use: you never get to see the future when you forecast.
2. **Compare with a naive baseline.** The simplest forecast is "in 14 days it will look like today". A model is only useful if it beats that.
3. **Measure the error** with MAE (mean absolute error): the average number of patients per million by which the forecast misses.

Result: see `data/ml_results.csv`. The model's error is lower than the naive baseline's.

## What it does NOT prove
- It forecasts; it does not explain **why** hospitals fill up.
- It was tested on 32 countries with good reporting; it may not carry over to countries with sparse data.
- New variants or policy changes can break patterns learned from the past.

## Interview Q&A (short answers)
**Why gradient boosting?** It handles non-linear relationships and mixed inputs well, needs little tuning, and is a strong default for tabular data.
**How did you avoid overfitting?** I trained on the past and tested on a later period the model never saw, and I compared it with a naive baseline.
**Which feature mattered most?** Today's inpatient count, which is expected: hospital occupancy changes slowly. Cases added a smaller, real signal.
**Why not just use cases to predict hospitals?** The relationship changes after vaccination, which is why the vaccination rate is an input and why the project also measures the case-to-hospital ratio by vaccination phase.
**What would you do next?** Add regional data and booster rates, forecast ranges instead of single numbers, and re-test as new waves arrive.
