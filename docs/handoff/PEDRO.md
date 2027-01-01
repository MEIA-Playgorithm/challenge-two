# Handoff for Pedro: planning and frontend

Read [README.md](README.md) first. It lists the files that you own, the shared files and the contract with Allen.

You can paste the section "Prompt for Claude Code" into a new Claude Code session at the repository root, on your branch `feature/report-planning`.

## Where we are

| Method | Where | State |
|---|---|---|
| Genetic algorithm + local search: starting five and 240 minutes | decisions service, `PlanService` | Less than 0.01% below the exact best plan (`exact_plan.py`) |
| MDP: substitution order, 1 for each quarter | decisions service, `substitution_mdp_service.py` | +1.13% over a fixed order |
| MDP: effort over the next games | `next_games` | 55.2% against 55.0% for the goal |
| AHP: the coach's priorities | `ahp` | In the app, not in the report |
| Evaluation on 60 real games | `ai/evaluation/`, `backend/evidence/decisions.json` | No clear difference from the real coach |

## What the report defines and the app lacks

Sections: `latex/seccoes/rotacoes.tex`, `substituicoes.tex`, `horizonte.tex` and `experiencias.tex`.

| # | In the report | In the app today | What to do |
|---|---|---|---|
| 1 | Rotation objective J = Σ Uᵢ·mᵢ/48 + λ·Σ βᵢ·sᵢ, with λ = 1 | No starting-five term (β) | Add the term to the GA objective. Use Allen's `LineupService.coefficients` (contract in README.md). Use a fake service that returns `{}` until it lands. |
| 2 | Rotations and next games by CP-SAT (OR-Tools) | GA + local search. AGENTS.md forbids OR-Tools. | **Decide on day 1.** See "Decision: CP-SAT" below. |
| 3 | Rotation limits: 12 blocks of 4 minutes, 2 G, 2 F and 1 C in each block, 8 to 10 players, 8 to 36 minutes, at most 3 blocks in a row | 5 to 10 players by default. The block rules live in the MDP. | Check each limit in the app. Fix the app, or write the difference into `docs/REPORT_SUGGESTIONS.md`. |
| 4 | Substitutions: 4 policies on the same MDP (exact dynamic programming, GA policy, fixed order, greedy), 500 context paths (seed 10042), sensitivity for persistence 0.3 to 0.8 and fatigue 0 to 0.16 | MDP against a fixed order only | Add the GA policy and the greedy policy to `ai/evaluation/`, with the 500 paths and the sensitivity grid. Show them on Models, Decisions. |
| 5 | The context matrix P (0.6 on the diagonal), the bonus 0.4·A or 0.4·R, fatigue f = 0.08, entry cost κ = 0.15 | `persistence`, `CONTEXT_BONUS = 0.4` exist | Check that every value matches the report, or write the differences into `docs/REPORT_SUGGESTIONS.md`. |
| 6 | Next games: shared minute limits and the chance to reach a win goal | MDP of the effort | Check the shared limits against `horizonte.tex`. Add any missing one. |

### Decision: CP-SAT

The report says that the rotation and the next games use CP-SAT. The app uses a GA, and the scripts in `scripts/plan_rotation.py` and `scripts/plan_horizon.py` still use CP-SAT.

- **Option A (recommended):** keep the GA in the app. Write into `docs/REPORT_SUGGESTIONS.md` that the scripts use CP-SAT and the app uses the GA + local search, with the comparison with the exact best plan. The report says so at the end. This needs no new dependency, and the app already has an exact yardstick.
- **Option B:** add a CP-SAT endpoint to the decisions service as a second solver. Show GA against CP-SAT on Models, Decisions. This adds OR-Tools and changes a rule in `AGENTS.md`.

The user's goal is "everything that the report defines is done". Option A meets it once the report describes the app correctly, at the end. Option B meets it literally. Choose with the team.

## What to build

### Part 1: planning (items 1 to 6)

Do them in the order of the table. Item 1 depends on Allen, so build it with the fake service first.

### Part 2: frontend (every page except Models)

1. **Team logos are wrong.** `frontend/src/components/Media.tsx` loads `https://cdn.nba.com/logos/nba/{id}/global/L/logo.svg`. That address always gives the newest logo. For Houston it gives the 2026-27 red triangle, but the replay is the 2025-26 season.
   - Fix: keep the 30 logos of 2025-26 in `frontend/src/assets/logos/{team_id}.svg`, and load them from there. Keep the local crest as the fallback.
   - Check all 30 teams against the 2025-26 logos. Houston is the one we know is wrong.
   - The season picker shows older seasons. The 2025-26 logo for every season is acceptable, but mark it with a `shortcut:` comment.
2. **Dark parts of logos:** some logos have dark navy parts (#061922), close to the page background (#061713). Check them on the dark cards. If needed, draw a light round backdrop behind each logo in `app.css`.
3. **Polish:** go through each view at 1,280 x 800 and at 375 x 812 (phone):
   - no page scroll on wide screens
   - no table that scrolls sideways
   - loading, slow and error states (`?state=loading`, `slow`, `error`)
   - Use the skills `impeccable` or `design-taste-frontend` for the review.
4. **Strategy tab:** when the coach changes the priorities, the win chance does not change until a refresh. Make the plan and the win chance update, or say clearly on the screen that the coach must plan again.
5. Keep the rules of `AGENTS.md`: plain CSS in `app.css`, no component library, colours as CSS variables, every number from the backend.

### Part 3: guides

Do not change `latex/`. The report is updated at the end, from these guides.

1. Update `docs/GAME_PLAN.md`, `docs/NEXT_GAMES.md`, `docs/DECISION_EVALUATION.md`, `docs/DEMO.md` and `AGENTS.md` with each change of Part 1 and Part 2.
2. Make sure that each new method of the app has its definition in a guide: AHP, the GA and its local search, the effort MDP of the next games, the substitution MDP of the app and the decision evaluation. The report takes its text from there later.
3. Keep `docs/REPORT_SUGGESTIONS.md` up to date: add each new difference between the app and the report, and each new result for the report.

## Order and time

| Day | Work |
|---|---|
| 29 Dec | Make your branch from `feature/evaluate-decisions`, agree on the contract with Allen, decide on CP-SAT. Fix the logos. |
| 30 Dec | Part 1, items 1 (with the fake service), 3 and 5. |
| 31 Dec | Part 1, items 4 and 6. Open a pull request. |
| 1 Jan | Part 2, steps 2 to 4. Connect Allen's β when it lands. |
| 2 Jan (freeze) | Fixes only. |

If time runs out, cut the sensitivity grid of item 4 first. Never cut the logos, because the examiners see them.

### At the end: the report

After the freeze, and only then, the team updates `latex/` from the guides and `docs/REPORT_SUGGESTIONS.md` (the ready text is in `docs/report_suggestions.patch`). The paper is due on 10 January.

## Prompt for Claude Code

```
Read AGENTS.md, docs/handoff/README.md and docs/handoff/PEDRO.md. I am Pedro. I own the
planning and the frontend except the Models page. Work on my branch feature/report-planning.

Goal: the app must do every planning method that the report defines
(latex/seccoes/rotacoes.tex, substituicoes.tex, horizonte.tex, experiencias.tex), the
guides in docs/ must describe every method that the app has, and the frontend must be
better. Do not change latex/: the report is updated at the end.

Start with Part 2, step 1 of PEDRO.md: the team logos. The NBA CDN gives the newest logo,
which is wrong for the 2025-26 replay (Houston is the known case). Store the 30 logos of
2025-26 locally and load them from there. Then do Part 1 in the order of its table.
Ask me before you choose CP-SAT option A or B.

Change only the files that README.md gives to me. For a shared file, add lines only.
Use a fake LineupService that returns {} until Allen's version lands.
Never change database/init/schema.sql: ask Allen for any new column. When Allen merges a
"Schema:" pull request, reset the database (docker compose down -v, docker compose up -d
--build, POST /preparation, python src/train.py) before you test.
Run all the checks of AGENTS.md for each part you change, and test in the running app.
Do not commit until I ask.
```
