# Frontend

The frontend is a single-page app for the Playgorithm coach management system. We build it with React, Vite, [Mantine](https://mantine.dev) and `react-router`. Mantine is open source (MIT licence). The Vite setup and the `/health` plugin follow challenge-one.

## Run with Docker

From the repository root, run:

```bash
docker compose up -d --build frontend
```

Open [http://localhost:4173](http://localhost:4173). `GET /health` at the same address returns `{"status": "ok"}`. The header shows whether the backend answers.

## Run on your computer

You need Node.js 22.22 or newer.

1. Go to the folder: `cd frontend`
2. Install the dependencies: `npm ci`
3. Start the development server: `npm run start:dev`

The server reloads the page when you change a file. `npm run dev` does the same. Vite prints the address, normally [http://localhost:5173](http://localhost:5173). To build for production, run `npm run build`.

## Configure the frontend

The backend address comes from the Vite variable `VITE_API_URL`. The default is `http://localhost:8000`. The app reads it in `src/config/env.ts`.

To change the address on your computer:

1. Go to the folder: `cd frontend`
2. Copy the example file: `cp .env.example .env` (on Windows PowerShell: `Copy-Item .env.example .env`)
3. Edit `VITE_API_URL` in `.env`.

Vite reads the variable at build time. After you change it, restart the development server or run `npm run build` again.

In Docker, `VITE_API_URL` is a build argument. Set it in `docker-compose.yaml` under `frontend.build.args`, then rebuild with `docker compose up -d --build frontend`.

Do not commit `.env`. The `.env.example` file is safe to commit.

## Code organisation

```
src/
  main.tsx              renders App
  app/App.tsx           MantineProvider and the router
  theme/theme.ts        colours, design tokens and component defaults
  config/env.ts         reads VITE_API_URL, the backend address
  config/navigation.ts  the single list of pages
  api/                  backend calls; routes.ts lists every backend route
  hooks/                logic, for example useBackendHealth; hooks/season/ holds the pure functions of the Season page
  data/                 data of the Season page: the types and the real games from the backend
  components/
    <Name>/             one folder for each shared component, for example BackendStatus
    layout/<Name>/      one folder for each layout component, for example AppLayout and Footer
  pages/
    <Name>Page/         one folder for each page: HomePage, SeasonPage, ModelsPage, DataPage, NotFoundPage
```

Each component folder holds its `*.tsx` file and, when needed, its `*.module.css` file.

`config/navigation.ts` is the single list of pages. The router, the breadcrumbs and the landing cards read it. The header has no navigation links and no mobile menu. You reach pages from the landing cards.

The app has a landing page (`/`), a Season page (`/season`), a Models page (`/models`) and a Data page (`/data`). Pages have no title row. The breadcrumbs show the page name, and `PageLayout` draws only the optional actions above the cards. `config/teams.ts` maps team ids to names and lists the teams for the team selects.

The Season page shows the real 2025-26 regular season of the chosen team. The page loads the games and results from `GET /season/{team_id}/games` (`api/season.ts`, hook `useSeasonGames`). The first call can take a few seconds. `data/season.ts` maps the real games. The page replays the season. A replay point is the number of games played. The hook `useSeason` holds it and saves it for each team in the browser under `playgorithm-season-replay-v1-<teamId>`. The default is 0. Games before the point show their real result. The other games count as not played. The next game is the first unplayed game ([plan step 2.2](../docs/IMPLEMENTATION_PLAN.md)). The page has 3 states. The calendar shows the games in a month grid and follows the next game. A next game card shows the next game, the replay date, the record and the games left. It has 3 buttons. "Plan this game" opens the game page. "Play next game" reveals the real result of the next game. "Restart" goes back to 0 games played. The result card of a later game has a "Jump to this game" button, which makes that game the next game. The game page of the next game has a Back to calendar button and 2 steps, Predict and Decide. Its state (the locks) starts fresh for each next game. A change of team closes an open game or review page. Both steps use the real players of both teams. The page loads them from `GET /season/{team_id}/games/{game_id}/players` (`api/season.ts`, hook `useGamePlayers`), once for each team, and waits for both. The first call can take about 2 minutes, because the backend builds the player tables once. A player with no earlier game is listed as "No earlier game" and is left out of Decide. Predict: the real win chance and the player stats. The win chance comes from `GET /season/{team_id}/win-chance/{game_id}` (`api/season.ts`, hook `useWinChance`). It uses the stored game result model, and the card shows the technique name. The first call can take about 2 minutes. The player stats come from the stored player model. A player with fewer than 5 games this season gets his last-10 average and an "average" badge, with no range. Each model stat shows a range, for example `21.4 (18-26)`. The range uses the validation RMSE (root mean squared error) of the model. The table has a Plays column with the chance that the player plays, from the stored availability model (`availability` in the players answer). A chance under 50% shows a "Doubtful" badge. Decide uses the chance to choose the starters: a player under 50% cannot start unless you lock him as Starter. A Matchup tab compares the likely starters of both teams, position by position. The starting five fills 2 guards, 2 forwards and 1 center. A slot with no player at its position takes the best remaining player. Decide: the genetic algorithm (GA) plans the starting five and the minutes together, and an MDP (Markov decision process) plans the substitutions. Decide has 3 cards. The hooks `usePlan` and `useSubstitutions` call the backend (`api/planning.ts`), and `useNextGame` joins their answers. Both wait 250 ms after each change of a lock. The Players card (`DecideView.tsx`) lists each player with the production (points + 1.2 rebounds + 1.5 assists), the chance to play (a "Doubtful" badge under 50%), the predicted minutes, the value per minute and a Lock control (Free, Starter or Out). A "Tired" badge marks a tired player. The Game plan card comes from `POST /season/{team_id}/games/{game_id}/plan` ([plan](../backend/README.md#plan-the-game)). It shows the value, the solve time and a "Meets all limits" badge (or "Breaks a limit"). It shows the starting five with the slot (G, F or C) of each starter. A badge such as "C at F" marks a player off his position, and an off-position player counts 0.8. A player under 50% to play cannot start unless you lock him Starter. The card also shows a minutes table and a convergence line (`Convergence.tsx`) of the best value of each generation of the GA. The limits in the card text come from the backend answer. If the locks make a plan impossible, an alert "No plan" shows the message. The Substitutions card comes from `POST /season/{team_id}/games/{game_id}/substitutions` (`RotationTimeline.tsx`). It shows 12 blocks of 4 minutes with 5 players in each block, and the lineups of the Balanced context. A light cell marks a player who enters. A line shows the expected value and "MDP solve: N states, X ms". When the MDP gives no plan, an alert "No MDP plan" shows the message. The game page has no Evaluate step, no ranking table, no presets and no rest plan. The game review of past games still uses the browser `defaultMinutes` and `planMargin` in `hooks/season/lineup.ts`. The button "Play the game" reveals the real result and returns to the calendar. Click a played game in the calendar and press Review (`/season?review=<gameId>`) to compare the prediction made before that game with the result and the box score, with the mean absolute error. The review uses the same real win chance and the real players, and reads the real box score from `GET /season/{team_id}/games/{game_id}/box-score` (hooks `useGameReview`, `useGamePlayers` and `useBoxScore`). The review table has a "Plays pred / act" column with the predicted chance and the real result (yes or no). An "Availability accuracy" tile counts the players for whom a chance of 50% or more matched the real result, and shows the share of an "always plays" guess to compare with. It shows "Loading" until they arrive. The calendar card has a Calendar / Roster switch. The Roster tab (`RosterTable.tsx`) shows the real players of the team before the replay date, from `GET /season/{team_id}/roster?before=<date>` (`useSeasonRoster`). The replay date (`replayDate` in `useSeason`) is the date of the next game, or the day after the last game when the season is over. The roster updates when the replay moves. The first load can take about a minute. The switch has a third option, Errors ([plan step 5.2](../docs/IMPLEMENTATION_PLAN.md)). The hook `useSeasonPredictionErrors` calls `GET /season/{team_id}/prediction-errors` (`api/season.ts`) the first time you open Errors, because the first call takes about 3.5 minutes. `ErrorsView.tsx` shows a loader until the rows arrive and an error text when the call fails. The hook `usePredictionErrors` pools only the games before the replay point. The MAE is the sum of the error sums divided by the sum of the players. Log loss and Brier are means over the games. The view has tiles (win accuracy "N of M", log loss, Brier, availability accuracy with the "always plays" share, and the MAE of points, rebounds and assists, with the technique names), 2 running lines (win accuracy and points MAE) and a table of the last 5 played games. It shows "No played games yet" when the replay point is 0. The switch has a fourth option, Wins ([plan step 5.3](../docs/IMPLEMENTATION_PLAN.md)). The hook `useExpectedWins` calls `GET /season/{team_id}/games/{game_id}/expected-wins` (`api/season.ts`, `routes.expectedWins`) for the next game. It calls nothing when the season is over. The first call takes about 1.5 to 2 minutes, a new game then takes under 10 s, and a cached call is instant. `WinsView.tsx` shows a loader until the answer arrives and an error text when the call fails. The headline reads, for example, "Expected wins: 52.8 (90% range 49 to 57)". Tiles show the record so far, the games left and the expected final record. An SVG histogram draws the simulated share as bars and the exact probability as a line, and it highlights the 90% range. A note gives the largest gap between the simulation and the exact value, in points. A list shows the next 5 games with their win chances. The view never shows `actual_final_wins`, the real final total, because it is the future of the replay. The hooks `useSeasonGames`, `useSeasonRoster`, `useSeason` and `useNextGame` hold the logic. The pure functions are in `hooks/season/`.

The Models page (`pages/ModelsPage/`, call in `api/models.ts`, hook `useTrainedModels`) has 3 tabs: Game result, Player stats and Availability. Each tab uses `ModelView.tsx` and shows one card for the trained model of its name. The hook calls `GET /training/models` once and picks the model by name. The card shows the technique, the target, the train, validation and test rows with their season labels, a feature list that you can open and close, and a table of the validation and test metrics. A classifier shows accuracy, log loss, Brier score and ROC AUC (area under the curve). A regressor shows the mean MAE and, for each target, the MAE, RMSE and R2. A tab shows a note to run `python src/train.py` when its model is missing (status 404).

The Data page (`pages/DataPage/`, calls in `api/data.ts`) has 4 tabs. The Catalogue tab (`CatalogueView.tsx`) lists every CSV file in the data folder, grouped by source, with its size and column count. The 4 training files have a "Used in training" badge and an Open button. The Raw, Processed and Features tabs share one view, `TableView.tsx`. It shows a summary of rows, column types and missing values, and the rows, 50 for each page. Raw shows the 4 raw tables that training reads. Processed shows games, team games and player games. Features shows game features, player features and availability features. The hooks `useDataPage`, `useCatalogue`, `useTableView`, `useTableSummary` and `useTableRows` hold the logic. The page calls `GET /data/catalogue` and, for each group (`raw`, `processed` and `features`), `GET /data/<group>`, `GET /data/<group>/{name}/summary` and `GET /data/<group>/{name}/rows`. The first load of Processed or Features takes about 80 seconds, because the backend prepares every table once. Later calls take under a second.

Rules for the code:

- Use Mantine components, the theme and style props as much as possible.
- Keep colours and design tokens only in `theme/theme.ts`. The theme exposes them as CSS variables through `cssVariablesResolver`.
- Set component defaults in the theme with `X.extend(...)`.
- Put other custom CSS for one component in a CSS module next to that component. Use Mantine or theme CSS variables in it.
- Write no `style={{}}`, no `styles={{}}` and no raw colour values in JSX. Mantine spacing and layout props such as `p`, `mt`, `gap` and `c="dimmed"` are fine.
- Use the team blog (playgorithm.blogspot.com) colours in a dark scheme: page background `#061713`, cards `#0f1e1b` with a thin mint border, mint accent `#2ef2b3`, white text and dimmed text `#8fb3a9`. Set them in `theme/theme.ts`.
- Use the full window width (a fluid container) and fit each page in the window on wide screens: no page scroll. Show long content inside cards (`PanelCard` with a scroll area, tabs or pagination). Narrow screens may scroll the page.
- Take only the layout and feel from Apple design: a calm layout, whitespace, a large radius and the system font stack.
- Keep the header simple. It is sticky, translucent and blurred. It shows the breadcrumbs ("Playgorithm › Page") on the left. On the right it shows the "Your team" selector and the backend status. The chosen team is saved in the browser (default: Boston Celtics) and the Season page uses it. The first crumb links home. An inner page may add one more crumb with `useExtraCrumb` (for example the game page on `/season?game=<id>`). Its page crumb then links back to the page. Add no header links, no mobile menu and no separate breadcrumbs row.
- To add a page, create `pages/<Name>Page/<Name>Page.tsx`, add one entry to `config/navigation.ts` and add its path and element to the `elements` object in `app/App.tsx`. TypeScript reports an error if a page has no element. Do not add a `Route`, because `App.tsx` builds the routes from `pages`.
- Draw in components and put the logic in hooks.
- Send every HTTP call through `api/`, and write every route in `api/routes.ts`.
- Read the backend address from `config/env.ts` (`VITE_API_URL`). Never hard-code a URL.
