import { useEffect } from "react";
import {
  getClosing,
  getExpectedWins,
  getGamePlayers,
  getGameRead,
  getPredictionErrors,
  getRoster,
  getSeasonGames,
  getTradePlayers,
  getWinChance,
  postAbsences,
  postGoals,
  postHorizon,
  postRest,
  postSubstitutions,
} from "../api";
import { firstGoals, firstHorizon, firstRest } from "../lib/requests";
import { useReplay } from "./replay";

const PAUSE = 400; // the page on screen asks first

// Loads the next pages of the coach in the background, 1 answer at a time, so they open at once. The quick
// answers come first, then the long ones in the order of a game day. The answers stay in the memory of src/api, and an error waits for the page that needs it.
export function Preload() {
  const { team, nextGame, gamePlan, games, played } = useReplay();
  const gameId = nextGame?.game_id;
  const oppId = nextGame?.opponent_id;
  const date = nextGame?.date;
  const left = games.length - played;
  // The plan on screen, or the recommended one before the coach opens the Game plan.
  const shown = gamePlan && gamePlan.gameId === gameId ? gamePlan.tried[gamePlan.current]?.score.request : undefined;
  const plan = shown ? JSON.stringify(shown) : "";

  useEffect(() => {
    if (!gameId || !oppId || !date) return;
    let live = true;
    const load = async () => {
      const request = shown ?? (await getGameRead(team.id, gameId)).options[0]!.score.request;
      const steps: (() => Promise<unknown>)[] = [
        () => getWinChance(team.id, gameId),
        () => getGamePlayers(team.id, gameId),
        () => getGamePlayers(oppId, gameId),
        () => getGameRead(team.id, gameId),
        () => postSubstitutions(team.id, gameId, request),
        () => getClosing(team.id, gameId, "careful"),
        () => getTradePlayers(team.id, gameId, team.id),
        () => getTradePlayers(team.id, gameId, oppId),
        () => getRoster(team.id, date),
        () => postGoals(team.id, gameId, firstGoals(request)),
        () => postRest(team.id, gameId, firstRest(request, left)),
        () => postAbsences(team.id, gameId, request),
        () => getExpectedWins(team.id, gameId, null),
        () => postHorizon(team.id, gameId, firstHorizon(request, left)),
        () => getPredictionErrors(team.id),
      ];
      for (const step of steps) {
        if (!live) return;
        await step().catch(() => null);
      }
    };
    const timer = window.setTimeout(() => void load().catch(() => null), PAUSE);
    return () => {
      live = false;
      window.clearTimeout(timer);
    };
    // plan stands for the request on screen.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [team.id, gameId, oppId, date, left, plan]);
  return null;
}

// The schedule and the next game of a team that the coach points at, before the click.
export const preloadTeam = (teamId: string) => void getSeasonGames(teamId).catch(() => null);
