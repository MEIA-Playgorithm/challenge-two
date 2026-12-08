import { useMemo } from "react";
import type { Game } from "../data/season";
import { reviewGame } from "./season/review";
import useBoxScore from "./useBoxScore";
import useGamePlayers from "./useGamePlayers";
import useWinChance from "./useWinChance";
import type { Season } from "./useSeason";

// The review of a played game. The win chance, the players with their predictions and the box score are real.
// The predictions use only the games before this one. The box score is the real result of the game.
const useGameReview = (season: Season, game: Game) => {
    const winChance = useWinChance(season.team.id, game.gameId);
    const players = useGamePlayers(season.team.id, game.gameId);
    const box = useBoxScore(season.team.id, game.gameId);
    const chance = winChance.winChance?.win_probability;
    const review = useMemo(
        () => (players.players && box.boxScore ? reviewGame(players.players, box.boxScore, chance) : undefined),
        [players.players, box.boxScore, chance],
    );
    return { review, loading: players.loading || box.loading, error: players.error ?? box.error, winChance, chance };
};

export default useGameReview;
