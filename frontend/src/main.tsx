import "@fontsource/barlow/400.css";
import "@fontsource/barlow/500.css";
import "@fontsource/barlow/600.css";
import "@fontsource/barlow-condensed/500.css";
import "@fontsource/barlow-condensed/600.css";
import "@fontsource/barlow-condensed/700.css";
import "./styles/app.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Shell } from "./components/Shell";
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

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <ReplayProvider>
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
      </ReplayProvider>
    </BrowserRouter>
  </StrictMode>,
);
