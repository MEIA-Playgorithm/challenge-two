// Who makes the difference in a game: the points that each player adds to the predicted margin.
// The win model reads 1 number for the players of a team: the mean of their values, weighted by their usual minutes
// (features/player_value.py). This takes that number apart, so the players add up to the reason on the page.
import type { GamePlayer, ModelVersion, WinChance } from "../api";
import { calledUp } from "./squad";

const ROTATION = 10; // the players with the most usual minutes count, as in the model

export type Worth = { player: GamePlayer; points: number };
export type FaceOff = { us: Worth[]; them: Worth[]; usTotal: number; themTotal: number };

// The points of margin for 1 point of value, in the version of the model that made this prediction.
export function valueWeight(models: ModelVersion[], win: WinChance): number | null {
  const model = models.find((m) => m.name === "game_result" && m.version === win.model_version)?.model;
  const place = model?.features.indexOf("diff_lineup_value") ?? -1;
  return place < 0 ? null : (model?.coefficients[0]?.[place] ?? null);
}

function rotation(players: GamePlayer[]) {
  const can = players.flatMap((p) => (p.availability > 0 && !calledUp(p) && p.minutes && p.margin_value !== null ? [{ player: p, minutes: p.minutes, value: p.margin_value }] : []));
  return can.sort((a, b) => b.minutes - a.minutes).slice(0, ROTATION);
}

// Every player is measured against the weakest player of the 2 rotations. This moves both teams by the same points, so
// the difference between the teams does not change, and nobody has a number below 0.
export function faceOff(us: GamePlayer[], them: GamePlayer[], weight: number): FaceOff | null {
  const [ours, theirs] = [rotation(us), rotation(them)];
  if (ours.length < 5 || theirs.length < 5) return null;
  const weakest = Math.min(...ours.map((p) => p.value), ...theirs.map((p) => p.value));
  const worth = (side: typeof ours): Worth[] => {
    const minutes = side.reduce((sum, p) => sum + p.minutes, 0);
    return side.map((p) => ({ player: p.player, points: (weight * (p.value - weakest) * p.minutes) / minutes })).sort((a, b) => b.points - a.points);
  };
  const total = (side: Worth[]) => side.reduce((sum, p) => sum + p.points, 0);
  const [left, right] = [worth(ours), worth(theirs)];
  return { us: left, them: right, usTotal: total(left), themTotal: total(right) };
}
