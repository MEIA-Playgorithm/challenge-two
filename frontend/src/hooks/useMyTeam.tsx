import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { teamOptions } from "../config/teams";

const STORAGE_KEY = "playgorithm-my-team";
const DEFAULT_TEAM_ID = "1610612738";

type MyTeam = { teamId: string; setTeamId: (teamId: string) => void };

const MyTeamContext = createContext<MyTeam>({ teamId: DEFAULT_TEAM_ID, setTeamId: () => undefined });

const loadTeamId = () => {
    try {
        const saved = window.localStorage.getItem(STORAGE_KEY);
        if (saved && teamOptions.some((option) => option.value === saved)) return saved;
    } catch {
        // The saved team is not available. Use the default.
    }
    return DEFAULT_TEAM_ID;
};

// The team the coach chose. It is saved in the browser. The default is Boston Celtics.
export const MyTeamProvider = ({ children }: { children: ReactNode }) => {
    const [teamId, setTeamId] = useState(loadTeamId);

    useEffect(() => {
        try {
            window.localStorage.setItem(STORAGE_KEY, teamId);
        } catch {
            // Saving is optional. The choice still works without it.
        }
    }, [teamId]);

    return <MyTeamContext.Provider value={{ teamId, setTeamId }}>{children}</MyTeamContext.Provider>;
};

const useMyTeam = () => useContext(MyTeamContext);

export default useMyTeam;
