# Evaluate players and starting lineups

Element 3 evaluates player production and starting-lineup associations with game outcomes.
Run the experiment after preparing the shared datasets:

```bash
.venv/bin/python scripts/train_performance.py
.venv/bin/python -m unittest discover -s tests
```

The default inputs are `data/processed/games.csv` and `player_games.csv`.
Use `--data-dir` and `--output-dir` to change paths.
The [experiment report](../reports/performance/RESULTS.md) contains measured results.
The environment versions are recorded in `requirements-ml.lock`.

## Evaluate player production

We predict points, total rebounds and assists for each appearance.
These separate targets avoid imposing arbitrary weights on a single player score.
Each row requires recorded participation and five earlier appearances in the same season.
This is a conditional production model. It does not predict injuries, selection or availability.

Features contain home status, rest days and the number of available historical appearances, capped at ten.
They also contain five-game and ten-game means of seven statistics:
points, rebounds, assists, steals, blocks, turnovers and field-goal attempts.
Histories reset each season and follow players across team changes within that season.
Every game on a calendar day receives features before that day's outcomes update histories.
Minutes are excluded because source minute encodings need further validation.
Career summaries and current-game box-score values are excluded from predictors.

We compare Ridge regression, Random Forest and the last-ten-appearance mean.
The selection criterion is validation mean absolute error, averaged across the three targets.
This equal weighting uses raw statistic units; points may dominate the criterion.
Imputation and scaling are fitted inside each training pipeline.
The selected estimator is refitted on training plus validation data.
If the historical mean wins, we retain that reference instead of forcing a learned estimator.
Test history updates use earlier observed test games, while model parameters stay fixed.

The test summary records observed production and actual points minus predicted points.
A positive residual means production exceeded the model's expectation.
It does not establish player quality or causal contribution to winning.
Use the eligibility flag to limit comparisons to players with at least 20 evaluated appearances.
Early-season and short-career appearances are absent, which affects representativeness.

## Evaluate starting lineups

We require exactly five distinct starters per team, with no player shared by both teams.
We exclude games with incomplete or invalid starter records and export their identifiers.
The basic and extended player sources share the large starter gap in 2021–22.
The coverage file shows exclusions by season.

Each game has one row. Its target is home points minus away points.
The sparse feature matrix assigns +1 to each home starter and −1 to each away starter.
A second candidate adds an indicator for each complete five-player combination.
Ridge regression reduces unstable coefficients for rare players and combinations.
We select the feature set and regularization on validation root mean squared error.
The home-mean baseline is also eligible for selection.
Unknown test players and combinations receive zero learned contribution.
The metrics include the number of unknown test player slots.

The intercept captures the fitted home advantage.
The lineup summary sums its player and combination coefficients, excluding the intercept.
These values are associations with full-game margin, expressed in points.
Coefficients depend on regularization and the observed opponents and teammates.
They are not causal player ratings, possession-based net ratings or adjusted on-court plus-minus.
Bench performance and coaching remain unmeasured confounders.

The summary also records the observed full-game margin when each quintet started.
Use its eligibility flag to restrict comparisons to quintets with at least ten test starts.
Observed starters are retrospective inputs. Their availability before tip-off is not verified.
This experiment does not reconstruct substitutions or evaluate all in-game combinations.
That extension requires validated court occupancy and score attribution at substitution boundaries.
Do not use these results to claim which substitution or lineup would cause a better outcome.

## Read the outputs

All files are written to `reports/performance/`:

| File | Contents |
| --- | --- |
| `RESULTS.md` | Measured results and scope |
| `metrics.json` | Validation candidates, test errors, counts and input SHA-256 hashes |
| `player_test_predictions.csv` | Actual, predicted and baseline values for each player appearance |
| `player_test_summary.csv` | Player production and residual summaries |
| `lineup_test_predictions.csv` | Actual and predicted full-game margins |
| `starting_lineup_test_summary.csv` | Starting-quintet associations and observed margins |
| `lineup_coefficients.csv` | Fitted player and quintet coefficients |
| `lineup_coverage.csv` | Accepted and excluded games by season |
| `excluded_lineup_games.csv` | Games rejected by starter checks |
| `player_model.joblib`, `lineup_model.joblib` | Fitted estimators and feature metadata |
| `_SUCCESS` | Successful completion of this experiment |

Training uses seasons starting in 2019 through 2023.
Validation uses 2024–25. The held-out test uses 2025–26.
We report mean absolute error, root mean squared error and R-squared.
The fixed split supports reproducibility but does not measure uncertainty across alternative seasons.
Model files use Python serialization; load only files from a trusted source.

## Score supplied starting quintets

After training, supply five player IDs for each side:

```bash
.venv/bin/python scripts/evaluate_lineup.py \
  --home 2544 203076 1626156 1630559 1629029 \
  --away 201939 203110 203952 1627780 1630228
```

This syntax example does not assert that those players form a current roster.
The command reports the expected full-game home margin and unknown player IDs.
It does not validate roster membership or predict a win probability.
The saved model includes data through 2024–25; use it only for later games when evaluating prospectively.


## Report families in the application

The new player_production family reproduces the script comparison with 17 inputs and three targets: points, rebounds_total and assists. It uses seasons 2019 through 2023 for fitting, 2024 for validation, and 2025 for test. Candidates are scaled, mean-imputed ridge with alpha 1 or 100 and mean-imputed random forest (80 trees, depth 12, minimum leaf 30, max_features 0.8, n_jobs 2, seed 42). The last-ten mean is a selectable baseline. Choose the smallest mean validation MAE across the three targets, refit on train plus validation, then score test. Per-target MAE, RMSE and R2 are saved along with every candidate comparison.

The operational player_performance model still supplies four targets including minutes. The report comparison has its own saved family so its three-target selection does not change planner minutes or introduce a fourth target into the forest's split criterion. Models / Player report shows both ridge settings, the forest and the baseline, with the selected model's per-target test errors.

The starting_fives family reads prepared games and player_games directly. It accepts exactly five distinct, disjoint starters per side. Missing, duplicate, overlapping or incomplete starters cause that game to be counted as excluded. Coverage is saved per season and displayed, including the 2021-22 gap in the NBA source. A valid player indicator is +1 for home and -1 for away. The second version also adds one signed indicator for each sorted whole five. Six candidates cross these two representations with ridge alpha 10, 100 and 1000, without scaling, using the sparse lsqr solver. Home mean participates in validation RMSE selection. Fit the vocabulary on training rows only; refit its vocabulary on train plus validation only after selection. Unseen test players or fives contribute zero and unknown player slots are counted.

The saved lineup coefficients measure association with full-game margin, not shared on-court performance or causal player value. The observed starting fives are retrospective. Models / Starting fives shows comparison, coverage and the largest and smallest player terms.

### Contract for Pedro

File: backend/src/ai/prediction/lineup_service.py

Constructor: LineupService(model_repository: ModelRepository, database: DatabaseSettings)

Method: coefficients(team_id: str, game_id: str) -> dict[str, float]

main.py creates app.state.lineup_service = LineupService(model_repository, database). dependencies.py exports LineupServiceDep. Pedro can inject this instance when replacing his stand-in; the decision implementation is unchanged here.

Keys are string player IDs. Values are signed beta coefficients in full-game margin points. A positive coefficient favours the player's own side: training uses +1 home and -1 away. The planner uses the best validation additive candidate or home-mean baseline, saved separately in planner_coefficients even when the overall winner includes quintets. This preserves the report rule that planning must not silently discard whole-five terms from a combined model. Legacy combined versions without additive planner evidence are ineligible. Whole-five terms are not part of this dictionary. Values have no fixed bound and no universal usual range; ridge settings and the data determine them. The unit test example returns {"1": 2.5, "2": -1.25}; this is synthetic, not an NBA estimate.

Each call finds the requested played or scheduled game and normalizes its day. Team membership is inferred from each player's latest positive-minute appearance strictly before that day. Actual starters of the requested game and future appearances are not consulted. The model must have both validation_season and its recorded training_last_season below the game's season, and training_last_day strictly before its day. The newest eligible saved version is used, even if inactive. No model is fitted during a request. A model fitted through 2024 is eligible for a 2025-season game but never a 2024-season game.

No eligible version returns {}. A home-mean additive planner winner also returns {} because it has no player coefficients. Unknown players are omitted, so Pedro keeps the zero-and-mark fallback. An unknown game/team combination raises InvalidDataError. Database connection failures propagate ServiceDownError through the existing database helper. The service does not call the ML server. Calls require prepared games, schedule and player_games and a saved starting_fives version with training-cutoff evidence. An active version is not required. Earlier replay seasons need their own eligible historical saved version; otherwise the service returns {} safely.

Read MODELS.md for test scope and measured fixture latency. NBA production-model metrics for this new application run are not available in the cloud because the raw NBA files remain on the unavailable Mac. Existing reports/performance/metrics.json remains the script reference and is not an application run.
