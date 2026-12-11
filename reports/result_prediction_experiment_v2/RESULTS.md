# Score-history prediction experiments

The selected candidate improved historical game accuracy from 67.15% to 68.46%.
It also reduced log loss and Brier score. This is a retrospective experiment, not a production replacement.

## Data and selection

We used 8,283 regular-season games from the local historical Games.csv file.
Season labels come from game identifiers. Calendar-year rules would misclassify the 2020 bubble games.
We excluded missing scores, zero scores and ties. Duplicate game identifiers cause an error.
All 1,230 historical test identifiers and outcome labels match the existing prediction report.

We compared 40 configurations:

- 24 Elo configurations vary update rate, home advantage, season retention and margin-of-victory updates.
- 16 logistic configurations vary feature groups, regularization and exponential smoothing.

The first validation fold trains on 2019-20 through 2022-23 and validates on 2023-24.
The second trains through 2023-24 and validates on 2024-25.
Selection minimizes the mean validation log loss across these folds.
The final candidate is fitted through 2024-25 and evaluated on 2025-26.
The project had already inspected 2025-26. These results are not a new untouched test.

## Features and optimizer

The candidate uses differences between home and away teams:

- Pre-day Elo, including a fixed home advantage.
- Mean point margin over the previous 5, 10 and 20 games and current season.
- Exponentially weighted point margin, with alpha 0.08.
- Previous-ten-game opponent-adjusted margin and win rate.
- Rest days, back-to-back status and games in the previous 3 and 7 days.
- Previous-ten-game margin variability.
- Previous-season mean margin, with decreasing weight as current-season history grows.

Opponent adjustment uses the opponent's pre-day Elo relative to 1,500, divided by 28.
This is an experimental strength proxy, not a calibrated points conversion.
The candidate does not include player availability, injuries, travel or box-score shooting features.

The standalone script uses standard-library Python to run without unavailable ML packages.
It fits standardized logistic regression with 160 deterministic batch-gradient steps.
The learning rate is 0.15. The L2 penalty is 0.001. The intercept is not penalized.
Standardization is fitted on each training partition only.
This optimizer is not the existing scikit-learn training pipeline.

All games on a day receive features before any results from that day update histories.
Test histories use completed earlier test games. These are rolling daily predictions.
They are not an opening-day forecast of the entire season.

## Measured results

| Model | Test accuracy | Correct / 1,230 | Log loss | Brier score |
| --- | ---: | ---: | ---: | ---: |
| Historical logistic | 67.15% | 826 | 0.603418 | 0.208063 |
| Historical Elo | 67.80% | 834 | 0.607955 | 0.209587 |
| Selected candidate | 68.46% | 842 | 0.595305 | 0.204201 |

The candidate corrected 55 historical-model errors and introduced 39 new errors.
Net improvement: 16 correct predictions, or 1.30 percentage points.

Validation accuracy was 66.34% and 67.16% in the two folds.
Validation log loss was 0.607387 and 0.602294.

For Boston, correct predictions increased from 59 to 60 out of 82 games.
Accuracy increased from 71.95% to 73.17%.

## Expected-win audit

Expected wins sum p for the home team and 1-p for the away team.
Each game contributes exactly one expected win across both teams.
The mean across a complete 30-team, 1,230-game season is therefore 41 wins by construction.
That does not imply that individual teams have similar expected wins.

Historical team expectations ranged from 21.86 to 64.43 wins.
Candidate expectations ranged from 21.36 to 62.28 wins.
Boston's historical expectation was 55.32, compared with 54.51 for the candidate and 56 observed wins.
Boston's aggregate expected-win error worsened slightly despite better classification accuracy.
Mean absolute expected-win error across all 30 teams improved from 4.68 to 4.22 wins.
These totals aggregate daily forecasts that incorporate earlier season outcomes.

The reported near-40 values could not be reproduced from the existing prediction CSV.
The UI or other forecast execution that produced them has not been identified.
The current forecast script permits the following season while resetting most season features.
Median-imputed features and stale histories are a possible source of compressed probabilities, not a confirmed diagnosis.

## Uncertainty and checks

A paired bootstrap resampled complete game days, with 2,000 replicates and seed 42.
The 95% interval for candidate-minus-historical accuracy was -0.33 to +2.88 percentage points.
The corresponding log-loss interval was -0.01280 to -0.00335.
The accuracy interval includes zero. A reliable accuracy improvement is not established.
The log-loss improvement is more consistent under this resampling procedure.
These intervals condition on the fitted models and one season; they exclude training and selection uncertainty.

Four focused tests passed: same-day/future isolation, prefix invariance, training-only scaling and home/away aggregation.
The complete root test suite could not pass because numpy, pandas and joblib are missing in this session.
Git could not create the requested feature branch because .git/HEAD.lock is not writable.
No commit was created. The production scripts and model artifacts were not replaced.

## Reproduce

From the repository root, choose a new output directory:

```bash
python3 scripts/experiment_results.py --output reports/result_prediction_experiment_v3
python3 -m unittest discover -s tests -p test_experiment_results.py -v
```

Read metrics.json for every validation candidate and the fitted candidate coefficients.
Read test_predictions.csv for individual forecasts and team_wins.csv for the team audit.
Read paired_uncertainty.json for the paired bootstrap intervals.

Next, repeat these feature ablations in the existing ML pipeline, then add verified pregame availability.
Keep the historical baseline. Promote a candidate only after compatibility and full-environment checks.
