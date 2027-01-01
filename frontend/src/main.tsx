import "@fontsource-variable/archivo/wdth.css";
import font from "@fontsource-variable/archivo/files/archivo-latin-wdth-normal.woff2?url";
import "./styles/app.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Shell } from "./components/Shell";
import { Preload } from "./state/preload";
import { PlayProvider } from "./state/play";
import { ReplayProvider, SeasonGate } from "./state/replay";
import { HomeView } from "./views/Home";
import { SeasonView } from "./views/Season";
import { PlanView } from "./views/Plan";
import { SheetView } from "./views/Sheet";
import { PredictView } from "./views/Predict";
import { LookBackView } from "./views/LookBack";
import { PlayerView } from "./views/Player";
import { TradesView } from "./views/Trades";
import { ModelsView } from "./views/Models";
import { DataView } from "./views/Data";
import { NotFoundView } from "./views/NotFound";

// The font is asked for before the first request of the app, so the letters do not change width under the reader.
const early = Object.assign(document.createElement("link"), { rel: "preload", as: "font", type: "font/woff2", crossOrigin: "anonymous", href: font });
document.head.append(early);
const letters = Promise.race([document.fonts.load('16px "Archivo Variable"'), new Promise((r) => window.setTimeout(r, 400))]).catch(() => null);

const app = (
  <StrictMode>
    <BrowserRouter>
      <ReplayProvider>
        <PlayProvider>
        <Preload />
        <Routes>
          <Route element={<Shell />}>
            <Route index element={<HomeView />} />
            <Route path="season" element={<SeasonGate><SeasonView /></SeasonGate>} />
            <Route path="season/game/:gameId" element={<SeasonGate><LookBackView /></SeasonGate>} />
            <Route path="season/player/:playerId" element={<SeasonGate><PlayerView /></SeasonGate>} />
            <Route path="plan" element={<SeasonGate><PlanView /></SeasonGate>} />
            <Route path="sheet" element={<SeasonGate><SheetView /></SeasonGate>} />
            <Route path="predict" element={<SeasonGate><PredictView /></SeasonGate>} />
            <Route path="decide" element={<Navigate to="/plan?tab=subs" replace />} />
            <Route path="trades" element={<SeasonGate><TradesView /></SeasonGate>} />
            <Route path="models" element={<ModelsView />} />
            <Route path="data" element={<DataView />} />
            <Route path="*" element={<NotFoundView />} />
          </Route>
        </Routes>
        </PlayProvider>
      </ReplayProvider>
    </BrowserRouter>
  </StrictMode>
);
void letters.then(() => createRoot(document.getElementById("root")!).render(app));
