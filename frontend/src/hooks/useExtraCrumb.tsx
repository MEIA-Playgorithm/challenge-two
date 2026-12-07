import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

type CrumbState = { extra: string | undefined; setExtra: (label: string | undefined) => void };

const CrumbContext = createContext<CrumbState>({ extra: undefined, setExtra: () => undefined });

// Holds the one extra crumb that an inner page can add after its own crumb.
export const ExtraCrumbProvider = ({ children }: { children: ReactNode }) => {
    const [extra, setExtra] = useState<string>();
    return <CrumbContext.Provider value={{ extra, setExtra }}>{children}</CrumbContext.Provider>;
};

// The extra crumb of the open inner page, for the header.
export const useExtraCrumbLabel = () => useContext(CrumbContext).extra;

// A page calls this while an inner page is open. The crumb goes away when the label is undefined or the page closes.
const useExtraCrumb = (label: string | undefined) => {
    const { setExtra } = useContext(CrumbContext);
    useEffect(() => {
        setExtra(label);
        return () => setExtra(undefined);
    }, [label, setExtra]);
};

export default useExtraCrumb;
