import { useSearchParams } from "react-router";

// The open game page, kept in the URL as ?game=<id>. The review of a played game is ?review=<id>. Each change is a history entry, so the back button works.
// A game id from the URL, or undefined when it is missing or not a whole number.
const toId = (value: string | null) => (value !== null && value.trim() !== "" && Number.isInteger(Number(value)) ? Number(value) : undefined);

const useGameParam = () => {
    const [params, setParams] = useSearchParams();
    return {
        gameId: toId(params.get("game")),
        reviewId: toId(params.get("review")),
        openGame: (id: number) => setParams({ game: String(id) }),
        openReview: (id: number) => setParams({ review: String(id) }),
        closeGame: () => setParams({}),
    };
};

export default useGameParam;
