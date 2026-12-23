# Playgorithm frontend prototype

A clickable prototype of the Playgorithm frontend. It shows what [docs/SPEC_V2.md](../docs/SPEC_V2.md) asks the app to answer, with the real 2025-26 Boston Celtics season and invented predictions. By default it needs no backend. A build setting switches it to the real backend (see "Switch to the real backend").

## Run it

You need Node.js 22.22 or newer.

```bash
npm install
npm run dev
```

Open http://localhost:5173. The app opens on the demo replay point: 51 games played, the next game is Miami at home on 6 February 2026.

| Task | Command |
|---|---|
| Start the development server (port 5173) | `npm run dev` or `npm run start:dev` |
| Type check and build | `npm run build` |
| Serve the build | `npm run preview` |
| Check that the mock numbers are consistent | `npm run check:mock` |
| Extract the real data again from `data/csv/` | `npm run extract` (run `data/unzip.sh` first if `data/csv/` is missing) |

Docker runs `vite preview` on port 4173. The Vite config answers `GET /health` in development and in preview.

### Preview the screen states

Add `?state=` to any address. The state stays while you move between views.

| Value | What you see |
|---|---|
| `loading` | Every call waits forever: the loading state |
| `slow` | Every call takes 7 seconds: the loading state says how long it has waited |
| `empty` | The lists come back empty: the game players, the season games, the roster, the prediction errors, the player roles, the models, the data catalogue, the injury audit and the data tables |
| `error` | Every call fails: the error state with a "Try again" button |
| `offline` | The decisions service shows as offline on the start view, and a notice on every view says that plans, substitutions and the next games cannot be solved |

## Pages

| Route | What it shows |
|---|---|
| `/` | Home: team, replay point and services |
| `/season` | The season so far, with the Results, Roster, Prediction errors and Expected wins tabs |
| `/plan` | The game day hub, with the tabs Matchup, Rotation, Strategy, Substitutions and Next games |
| `/predict` | The predictions for the next game |
| `/trades` | A trade check with before and after plans |
| `/models` | Model scores, evidence and versions, and the chance to play rule |
| `/data` | The file catalogue and the injury report audit |
| `/decide` | Redirects to `/plan?tab=subs` |

Any other address shows a Not found page. The prototype has no Game page (a play-by-play simulation) and no Review page. We removed them on purpose, together with the play-by-play data.

## Demo

1. **Start.** Open `/`. Say: "We replay the real Boston season. The replay point stops before Miami on 6 February. Nothing after it is visible." Point at the season ribbon: wins go up, losses go down. Point at the services and models: all ready.
2. **Season.** Open **Season**. "33-18 so far." Open **Expected wins**, move the win target to 55 and read the chance. Say that the real final total never shows. Open **Prediction errors** to show how good the predictions were on the 51 games before.
3. **Game plan.** Open **Game plan**, the game day hub. **Matchup** is the scouting report: the predictions (win model, chance to play, expected team line) and what the game needs, with their AHP (analytic hierarchy process) weights. Hover any dotted number: the tooltip says which model it comes from. The Game plan panel on the right starts on the model plan and lists the 4 fixed profiles. Open **Rotation**, lock a player Out or set the most players to 9. Open **Strategy**, pick Rebounding. Click **Refresh win %**: "Your plan 1" joins the list with its win chance and a summary such as "Pritchard out, rebounding". Click any plan in the list to load it again.
4. **Substitutions and next games.** Open **Substitutions**: the MDP (Markov decision process) grid of 12 blocks of 4 minutes, solved exactly per quarter, with its state count and time. Switch the context to **Need passing**: same minutes, new order. **Why this plan** shows the simple rules, the genetic algorithm against the greedy check, 10 seeds, contingency plans, and the GA and MDP formulations. Open **Next games**: the next 3 games planned together, one budget of 32 minutes per game per player (64 over a back-to-back) and a win goal. Click **Use tonight's minutes as caps**, then refresh.
5. **Front office.** Open **Trades**, send Sam Hauser, receive Andrew Wiggins, click **Evaluate trade**: before and after plans, each number labelled "estimate". Open **Models**: baselines, calibration, leakage tests and the "inspected" label on 2025-26. Click **Train new version**, then **Activate**. Open **Data**: the real file catalogue and the injury report audit.

To repeat the demo, click **Back to the demo point (before Miami)** on the start view.

## Switch to the real backend

Vite reads 2 settings at build time (`src/config.ts`):

| Setting | Meaning |
|---|---|
| `VITE_USE_MOCK` | `true` (default when unset) answers from the mock. `false` calls the backend. |
| `VITE_API_URL` | The backend address. Default `http://localhost:8000`. |

1. Copy `.env.example` to `.env`.
2. Set `VITE_USE_MOCK=false`.
3. Restart `npm run dev`, or run `npm run build` again.

In Docker, pass `--build-arg VITE_USE_MOCK=false`. In live mode the mock marker is hidden. A route the backend does not have yet answers 404, and the view shows its error state. `?state=loading`, `slow` and `error` work in both modes. `?state=empty` and `?state=offline` work in mock mode only.

## What is real and what is mock

By default the app runs on mock data. The only data access is `src/api/` (import from `src/api/index.ts`), with one function for each route. The real algorithms come later: the planning will use a genetic algorithm and a Markov decision process, and the ML (machine learning) will use linear regression and ridge.

**Real**, extracted from `data/csv/` by [scripts/extract_data.py](scripts/extract_data.py) into `src/data/`:

- the 2025-26 Boston schedule, results and overtime flags (`season.json`)
- every 2025-26 regular season result, for the team margin ratings (`league.json`)
- the 2025-26 box score rows of every player who played for Boston, or for Miami up to the demo game, including games for earlier teams (`players.json`)
- the last official injury report before 00:00 US Eastern of each Boston game, plus Miami for the demo game (`injuries.json`)
- the CSV catalogue (file sizes, columns) and the injury report audit counts per season (`catalogue.json`)

**Mock**, computed by `src/api/mock/` from the real facts with simple rules, so every number is consistent:

| Item | Rule |
|---|---|
| Game read (Plan view) | The stat we lose most to injuries, the opponent line against ours (Miami game only), a key opponent player out, and an underdog win chance each set an AHP judgment. The win chance of a plan is the game model plus 4 times its extra matchup value over the balanced plan, in log odds. |
| Coach priorities (Strategy tab, Trades) | Static mock data from AHP. A TODO in `src/api/mock/plan.ts` asks whether TOPSIS ranks the priorities better than AHP. |
| Next 3 games (Plan view) | Later games use the win model with ratings frozen at the replay point, rest from the schedule and no injury report. Each player has 32 minutes per game over the games left (up to 3) and 64 over a back-to-back. A player aged 33 or more plays one night of a back-to-back. The search tries every split of the budget in steps of 8 minutes (16 to 48 a game) and which night a load-managed player rests. A plan's win chance is the win model plus 4 times its value lost against the uncapped plan with the same fatigue, in log odds. The goal chance shares one strength shift across the games (sigma 0.35, Gauss-Hermite); the independent value is shown too. |
| Player predictions | 0.65 times the last 10 games mean plus 0.35 times the season mean; 80% range is 1.28 standard deviations of the last 10 games. Fewer than 5 games: last 10 average, labelled "average". |
| Chance to play | A backend rule, not a model: a player listed Out or Doubtful does not play (0%), every other listed player plays (100%). A coach lock wins. |
| Model versions | Version 1 of each model, kept in memory. **Train new version** adds a version with the same scores, because the data does not change. A page reload resets the versions. |
| Win chance | A margin formula on home court, both margin ratings, production of players Out or Doubtful and rest. The 5 largest terms and the intercept add up to the margin, which gives the win chance. |
| Game plan | A line-for-line port of the genetic algorithm of `decisions/` with the settings of `backend/config.yaml` (100 plans, 300 generations, seed 42), and a greedy allocation of 4-minute blocks over the 30 best starting fives as a check. The plan is the better of the two; both values show. With these settings the GA ends 1 to 5% below the greedy check. |
| Substitution order | A port of the exact finite-horizon MDP of `backend/src/ai/decision/substitution_mdp.py`, solved per quarter (the whole game passes the 50,000 state limit at 10 players). The state count and the time are real. |
| Season simulation | 10,000 runs with seed 42 and a strength shift of 0.35 log odds per run. |
| Model scores and evidence, player roles, trade values | Invented, anchored on the numbers in the spec (targets, today's scores, the frozen forward holdout run). |

`npm run check:mock` proves the rules hold on 3 games and 4 profiles: 240 minutes, at most 12 players, 2 G, 2 F and 1 C, locks honoured, a lock never raises the plan value, the plan is at least the GA and the greedy check, the MDP grid matches the minutes, the drivers add up to the win chance, AHP weights sum to 1, the 3-game budgets hold.

Every number a model produces carries a "Comes from" tooltip (`Src` in `src/components/ui.tsx`, texts in `src/lib/sources.ts`). In a table, the column header carries it.

### What the prototype does not cover

These cases show a message on screen instead of an answer:

- **Other teams.** Only Boston. The team selector says so.
- **Opponent players for other games.** Only Miami on 6 February has opponent rows. Other games show "Opponent players are in the prototype data only for Miami on 6 February 2026."
- **Trades.** You can receive Miami players only, and the trade runs on the 6 February game.
- **The first game of the season.** The player list needs the 2024-25 roster, which the prototype did not extract.
- **Raw table rows.** The raw CSV files are too large to ship. The Data view shows their columns only.

## Design

### Two directions

**A. Hardwood night (chosen).** The app is drawn like a court at night. The brand floor green `#061713` is the court, the mint `#2ef2b3` is the court lines and your team, and the ball orange `#ff8f4a` is the opponent. Numbers and headlines use a condensed scoreboard face (Barlow Condensed), reading text uses its regular width (Barlow). Each view opens with one sentence that answers its question. Basketball shapes carry the data: the season as a ribbon of wins and losses, the starting five on a half court, and the 48 minutes as a grid of 12 blocks with quarter marks.

**B. Scouting report.** A light paper clipboard: off-white sheets, pencil annotations, a serif for headlines, coach's marker strokes for the plan.

**Why A.** It keeps the brand colours as an anchor, so the team blog and the app look related. Dark green holds contrast on a projector, where thin pencil lines and light greys of B wash out. B also drifts towards the common "cream paper and serif" look. A puts its one bold idea in the place that matters most: the court and the 48-minute grid of the Substitutions tab. Everything else stays quiet.

### Choices

- **Navigation.** The header shows the Game plan step as a numbered strip. Season, Predictions, Trades, Models and Data sit apart as the front office. Under 1200 pixels the front office moves into a More menu. The replay chip on the right always says where you are.
- **One answer per view.** The big sentence at the top is the answer. The evidence sits below, and every model or basketball word has a dotted underline: hover it or focus it with the keyboard for a plain explanation.
- **Colour never alone.** Wins go up and losses go down. Badges have a shape (dot, diamond, dash) and a word. Role points have different shapes.
- **Mock marker.** A small striped tag sits at the bottom right of every view: "Prototype: predictions are mock data". Its "What is real?" button lists what is real.
- **Checked at** 1440x900, 1280x720 and 375x812, with no horizontal scroll.

### Libraries

| Library | Why |
|---|---|
| React 19, Vite 6, TypeScript (strict, `noUncheckedIndexedAccess`) | Asked for, and the team knows them |
| React Router 7 (`react-router-dom`) | One address per view, so the demo can jump straight to `/plan?tab=subs`, and `?state=` previews work |
| `@fontsource/barlow`, `@fontsource/barlow-condensed` | Fonts served by the app itself, so the projector laptop needs no internet |
| `tsx` (development only) | Runs `npm run check:mock` |

No component library and no chart library. Every chart here is a small, specific SVG (a ribbon, a half court, a rotation grid, a calibration plot). A chart library would cost more bundle and more styling work than these few hundred lines, and a component library would pull the look back towards a template dashboard. Native radios, checkboxes, ranges, selects and `<dialog>` give keyboard access for free. All the CSS sits in `src/styles/app.css`.

## Code map

| Path | What it holds |
|---|---|
| `src/main.tsx` | Loads the fonts and the CSS, and builds the router |
| `src/api/index.ts` | The only entry point of the data access. It re-exports every folder of `src/api/`. Views import only from here. |
| `src/api/<algorithm>/` | One folder for each algorithm: `data/`, `linear-regression/`, `ridge/`, `genetic-algorithm/`, `mdp/`, `ahp/` and `undecided/`. Each holds `types.ts` and, when the algorithm has its own routes, `routes.ts` (one function for each route). Ridge has no `routes.ts`. |
| `src/api/combined.ts` | The routes that mix algorithms (`getGamePlayers`, `getPredictionErrors`, `getGameRead`). Each type is built from the parts in the algorithm folders. |
| `src/api/common.ts`, `src/api/client.ts` | `common.ts` holds the small types that several algorithms share. `client.ts` holds the mock request helpers and the `getJson` and `postJson` helpers for the backend. `src/config.ts` reads the 2 build settings. |
| `src/api/mock/` | The mock layer: real facts (`facts.ts`), predictions (`predict.ts`), plans and coach priorities (`plan.ts`, `gameplan.ts`), the next games (`horizon.ts`), the substitution order (`mdp.ts`), model evidence (`evidence.ts`), model versions (`versions.ts`), data tables (`data.ts`) and the seeded random numbers (`rng.ts`) |
| `src/state/replay.tsx` | The replay point (kept in local storage), the locks and the coach priorities |
| `src/views/` | One file for each view |
| `src/components/` | The shell, the court, the rotation grid, the charts and small UI parts |
| `src/hooks/` | `useResource.ts`, which loads a resource and tracks its state |
| `src/lib/` | Formatting, the glossary (the plain explanations behind the dotted words) and the "Comes from" texts |
| `src/styles/app.css` | All the CSS |
| `src/data/` | The real facts as JSON |
| `scripts/` | `extract_data.py` (writes `src/data/`) and `check-mock.ts` (`npm run check:mock`) |

Each function in `src/api/` answers from the mock when `VITE_USE_MOCK` is on and calls the backend route named in its comment when it is off. Nothing outside `src/api/` changes. To add a data item, put it in the folder of the algorithm that computes it. Add a one-line comment that names the algorithm and the page. Put a route that mixes algorithms in `combined.ts`, with a type built from the parts. Read the [frontend data map](../docs/FRONTEND_DATA_MAP.md).

## Where the spec is unclear or wrong

1. **The player list rule misses a player who just joined by trade.** The rule lists "every player whose last game was for this team within 30 days" plus the injury report. Nikola Vucevic played for Chicago until early February and his first Boston game is the demo game, so the rule leaves him out. The spec says the demo "shows a traded player". The prototype adds a move to the new team the day after the last game for the old one, derived from the box scores. The backend needs a real transactions source.
2. **Prediction errors have no replay parameter.** `GET /season/{team_id}/prediction-errors` returns the whole season, so results after the replay point reach the browser and the view must filter them. Add a `before` query, or the view check "no result after the replay point is visible" depends on the frontend alone.
3. **The injury audit has no route and no shape.** "The data routes also report the injury audit" names neither. The prototype proposes `getInjuryAudit()` with per-season rows, player rows, matched ids and games with a report. It cannot show "rows excluded at each cutoff" yet.
4. **The plan objective ignores predicted minutes.** With only value per minute and 4% diminishing returns, the best plan gives a 17-minute backup centre 36 minutes. The prototype adds a mock rule: at most 10 minutes over the predicted minutes. The team should decide on a rule like this, or a stronger diminishing return.
5. **The plan does not value starting.** The objective counts only minutes, so a bench player can get 36 minutes while a weaker player starts (the default demo plan benches Vucevic for 36 minutes). Say if this is wanted.
6. **The whole-game MDP passes the state limit.** At 10 players the exact MDP over 12 blocks passes 50,000 states, in the backend too. The prototype solves each quarter exactly (10,000 to 99,000 states in total, under 1 second) and resets the streaks at each break. The backend should do the same or raise the limit.
7. **Contingency plans are empty in the demo.** Every Boston player on the 6 February report is Out, none is Questionable or Doubtful, so the "If out" tab has nothing to show. Pick another demo game if the team wants to show it.
8. **`rho` and `availability_threshold` are not explained.** The prototype reads `rho` as the 4% diminishing return and keeps the threshold at 50% with no control on screen.
9. **`ExpectedWins` keeps `exact` and `max_difference`.** With the strength shift they have no meaning (the spec says so for `exact`). Drop them from the shape.

### Where the spec and design pull apart

- **"One main answer per screen" against the game plan.** The plan must answer who starts, how long, in what order and why. The prototype keeps one hub with tabs (Decide was merged into it, `/decide` redirects to the Substitutions tab), so the plan being edited is always the one shown and refreshed.
- **Home, Season, Roster, Errors and Wins.** The spec lists 5 views. The prototype makes Home the start view (team, replay point, services) and puts Roster, Errors and Wins as tabs of Season.
- **Colour.** The spec leaves colours open. The prototype keeps the brand green and mint and adds one opponent colour (ball orange) and one warning colour (amber).
