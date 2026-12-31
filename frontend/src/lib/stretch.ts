// The story of a stretch of the season: plain counts on the real results and on what the app said before each game.
import type { GamePlayer, PredictionErrorGame, SeasonGame } from "../api";

export const isWin = (g: SeasonGame) => g.team_score > g.opponent_score;
export const marginOf = (g: SeasonGame) => g.team_score - g.opponent_score;
export const record = (games: SeasonGame[]) => {
  const wins = games.filter(isWin).length;
  return `${wins}-${games.length - wins}`;
};

// The last results that are the same: 3 is "3 wins in a row", -2 is "2 losses in a row".
export function streak(games: SeasonGame[]): number {
  const last = games[games.length - 1];
  if (!last) return 0;
  let n = 0;
  for (let i = games.length - 1; i >= 0 && isWin(games[i]!) === isWin(last); i--) n++;
  return isWin(last) ? n : -n;
}

export function streakWords(n: number): string | null {
  if (Math.abs(n) < 2) return null;
  return `${Math.abs(n)} ${n > 0 ? "wins" : "losses"} in a row`;
}

export type Stretch = {
  games: SeasonGame[];
  best: SeasonGame | null; // the largest win
  worst: SeasonGame | null; // the largest loss
  said: { right: number; of: number; expected: number } | null; // what the app said before these games
};

export function stretchOf(games: SeasonGame[], errors: PredictionErrorGame[] | null): Stretch {
  const sorted = games.slice().sort((a, b) => marginOf(b) - marginOf(a));
  const [best, worst] = [sorted[0], sorted[sorted.length - 1]];
  const ids = new Set(games.map((g) => g.game_id));
  const known = (errors ?? []).filter((e) => ids.has(e.game_id));
  return {
    games,
    best: best && isWin(best) ? best : null,
    worst: worst && !isWin(worst) ? worst : null,
    said: known.length === games.length && known.length > 0 ? { right: known.filter((e) => e.correct).length, of: known.length, expected: known.reduce((sum, e) => sum + e.win_chance, 0) } : null,
  };
}

const REGULAR = 20; // minutes per game of a player whose absence changes the plan

export type News = { out: GamePlayer[]; back: GamePlayer[] };

const SETTLED = 10; // games for this team that make a player a part of it
const LEADERS = 5; // or his place in the team by minutes: a star who comes back has no games this season

// The key players whose place in the next game is not the one they had in the game before it. games: how many each one
// played for this team this season.
export function newsBetween(before: GamePlayer[], now: GamePlayer[], games: Map<string, number>): News {
  const then = new Map(before.map((p) => [p.player_id, p.availability > 0]));
  const order = now.slice().sort((a, b) => (b.minutes ?? 0) - (a.minutes ?? 0));
  const changed = order.filter(
    (p, i) =>
      (p.minutes ?? 0) >= REGULAR &&
      (i < LEADERS || (games.get(p.player_id) ?? 0) >= SETTLED) &&
      then.has(p.player_id) &&
      then.get(p.player_id) !== p.availability > 0,
  );
  return { out: changed.filter((p) => p.availability === 0), back: changed.filter((p) => p.availability > 0) };
}
