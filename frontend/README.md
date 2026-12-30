# Playgorithm frontend

The web app for the coach, with the real 2025-26 NBA season. On Home, you pick 1 of the 30 teams and use the app as its coach. It reads every number from the backend.

## Run it

You need Node.js 22.22 or newer and a running backend (see the [backend README](../backend/README.md)).

```bash
npm ci
npm run dev
```

Open http://localhost:5173. On a first visit, the app opens as the coach of Boston with 51 games played: the next game is Miami at home on 6 February 2026. The browser keeps your team and your replay point.

| Task | Command |
|---|---|
| Start the development server (port 5173) | `npm run dev` or `npm run start:dev` |
| Type check and build | `npm run build` |
| Serve the build | `npm run preview` |

Docker runs `vite preview` on port 4173. The Vite config answers `GET /health` in development and in preview.

Vite reads 2 settings at build time (`src/config.ts`). To change one, copy `.env.example` to `.env`.

| Setting | Meaning |
|---|---|
| `VITE_API_URL` | The backend address. Default `http://localhost:8000`. |
| `VITE_NBA_CDN_URL` | The address of the player photos. Default `https://cdn.nba.com`. |

To preview a screen state, add `?state=loading`, `slow` (every call takes 7 seconds more) or `error` to an address.

## Pages

| Route | What it shows |
|---|---|
| `/` | Home: the next game, who is missing, the form of the team, the next steps, and the choice of the team and the day |
| `/season` | The season so far, with the tabs Results, Roster, Was the app right? and How many wins? |
| `/season/game/:gameId` | Look back: the plan of a played game next to the real minutes and points |
| `/season/player/:playerId` | One player: his games, his earlier seasons and his injury reports |
| `/plan` | The game day hub, with the tabs Matchup, Rotation, Strategy, Substitutions, Last quarter and Next games |
| `/sheet` | The game sheet: 1 page for the bench with the plan on screen. It prints on 1 A4 page |
| `/predict` | The predictions for the next game |
| `/trades` | A trade with any team, judged for both teams, and a search, with 1 team or with every team, for trades that both can accept |
| `/models` | Trust: 4 plain answers to "Can I trust it?", then the evidence and the versions of each model, the decisions and the rules |
| `/data` | The file catalogue, the injury report audit and the tables |
| `/decide` | Redirects to `/plan?tab=subs` |

Any other address shows a Not found page.

## Demo

The order of the demo, with what to do and what to say, is in [docs/DEMO.md](../docs/DEMO.md).

## Design

### Two directions

**A. Hardwood night (chosen).** The app is drawn like a court at night. The brand floor green `#061713` is the court, the mint `#2ef2b3` is the court lines and your team, and the ball orange `#ff8f4a` is the opponent. Numbers and headlines use a condensed scoreboard face (Barlow Condensed), reading text uses its regular width (Barlow). Each view opens with one sentence that answers its question. Basketball shapes carry the data: the season as a ribbon of wins and losses, the starting five on a half court, and the 48 minutes as a grid of 12 blocks with quarter marks.

**B. Scouting report.** A light paper clipboard: off-white sheets, pencil annotations, a serif for headlines, coach's marker strokes for the plan.

**Why A.** It keeps the brand colours as an anchor, so the team blog and the app look related. Dark green holds contrast on a projector, where thin pencil lines and light greys of B wash out. B also drifts towards the common "cream paper and serif" look. A puts its one bold idea in the place that matters most: the court and the 48-minute grid of the Substitutions tab. Everything else stays quiet.

### Choices

- **Navigation.** The header shows the 2 steps of game day as a numbered strip: Game plan and Game sheet. Season, Predictions, Trades, Trust and Data sit apart as the front office. Under 1200 pixels the front office moves into a More menu. The replay chip on the right always says where you are.
- **One answer per view.** The big sentence at the top is the answer. The evidence sits below, and every model or basketball word has a dotted underline: hover it or focus it with the keyboard for a plain explanation.
- **Words of a coach.** The pages use no names of methods and no statistics words. Only the technical parts of the Trust page name them, after a plain sentence. No page names a course.
- **A change is never silent.** A choice that the plan does not count yet has a mark, and 1 button updates the plan. The page then shows what changed.
- **Colour never alone.** Wins go up and losses go down. Badges have a shape (dot, diamond, dash) and a word. Role points have different shapes.
- **No page scroll** on windows wider than 1100 pixels, from 1280x720 and 1366x650 up. A view that does not fit is split with a switch. Only a long list of rows scrolls, inside its panel. At 1100 pixels and under, the panels stack and the page scrolls.
- **No sideways scroll on tables**, except the raw, processed and features tables of the Data page. On a phone, a table with the `fold` class stacks each row: the first cell on top, and the other values under it with their labels (`data-label`).

### Libraries

| Library | Why |
|---|---|
| React 19, Vite 6, TypeScript (strict, `noUncheckedIndexedAccess`) | Asked for, and the team knows them |
| React Router 7 (`react-router-dom`) | One address per view, so the demo can jump straight to `/plan?tab=subs`, and `?state=` previews work |
| `@fontsource/barlow`, `@fontsource/barlow-condensed` | Fonts served by the app itself, so the projector laptop needs no internet |

No component library and no chart library. Every chart here is a small, specific SVG (a ribbon, a half court, a rotation grid, a calibration plot). A chart library would cost more bundle and more styling work than these few hundred lines, and a component library would pull the look back towards a template dashboard. Native radios, checkboxes, ranges, selects and `<dialog>` give keyboard access for free. All the CSS sits in `src/styles/app.css`.

## Code map

| Path | What it holds |
|---|---|
| `src/main.tsx` | Loads the fonts and the CSS, and builds the router |
| `src/api/` | The only data access. Views import from `src/api/index.ts`. Read the [frontend data map](../docs/FRONTEND_DATA_MAP.md). |
| `src/state/replay.tsx` | The chosen team and the replay point (both kept in local storage) and the game plan of the next game |
| `src/views/` | The views |
| `src/components/` | The shell, the court, the rotation grid, the charts and small UI parts |
| `src/hooks/` | The logic of the views, for example `useResource.ts` |
| `src/lib/` | Formatting, the glossary, and the texts that say where each number comes from |
| `src/styles/app.css` | All the CSS |

Every number a model produces carries a "Comes from" tooltip (`Src` in `src/components/ui.tsx`). In a table, the column header carries it.
