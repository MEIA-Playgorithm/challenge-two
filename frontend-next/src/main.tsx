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
import { GameView } from "./views/Game";
import { PlanView } from "./views/Plan";
import { PredictView } from "./views/Predict";
import { ReviewView } from "./views/Review";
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
            <Route path="plan" element={<SeasonGate><PlanView /></SeasonGate>} />
            <Route path="predict" element={<SeasonGate><PredictView /></SeasonGate>} />
            <Route path="decide" element={<Navigate to="/plan?tab=subs" replace />} />
            <Route path="game" element={<SeasonGate><GameView /></SeasonGate>} />
            <Route path="review" element={<SeasonGate><ReviewView /></SeasonGate>} />
            <Route path="trades" element={<TradesView />} />
            <Route path="models" element={<ModelsView />} />
            <Route path="data" element={<DataView />} />
            <Route path="*" element={<NotFoundView />} />
          </Route>
        </Routes>
      </ReplayProvider>
    </BrowserRouter>
  </StrictMode>,
);
