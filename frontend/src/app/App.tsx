import type { ReactElement } from "react";
import { MantineProvider } from "@mantine/core";
import { BrowserRouter, Route, Routes } from "react-router";
import AppLayout from "../components/layout/AppLayout/AppLayout";
import { ExtraCrumbProvider } from "../hooks/useExtraCrumb";
import { MyTeamProvider } from "../hooks/useMyTeam";
import { pages, type PagePath } from "../config/navigation";
import DataPage from "../pages/DataPage/DataPage";
import HomePage from "../pages/HomePage/HomePage";
import ModelsPage from "../pages/ModelsPage/ModelsPage";
import NotFoundPage from "../pages/NotFoundPage/NotFoundPage";
import SeasonPage from "../pages/SeasonPage/SeasonPage";
import theme, { cssVariablesResolver } from "../theme/theme";

// Page component for each path in navigation.ts.
const elements: Record<PagePath, ReactElement> = {
    "/": <HomePage />,
    "/season": <SeasonPage />,
    "/models": <ModelsPage />,
    "/data": <DataPage />,
};

const App = () => (
    <MantineProvider theme={theme} cssVariablesResolver={cssVariablesResolver} forceColorScheme="dark">
        <MyTeamProvider>
            <BrowserRouter>
                <ExtraCrumbProvider>
                    <Routes>
                        <Route element={<AppLayout />}>
                            {pages.map((page) => (
                                <Route key={page.path} path={page.path} element={elements[page.path]} />
                            ))}
                            <Route path="*" element={<NotFoundPage />} />
                        </Route>
                    </Routes>
                </ExtraCrumbProvider>
            </BrowserRouter>
        </MyTeamProvider>
    </MantineProvider>
);

export default App;
