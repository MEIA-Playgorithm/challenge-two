import type { GamePlayer } from "../api";
import { shortReason } from "../lib/reasons";

// Why a player is out or in doubt, in a few words.
export const why = (p: GamePlayer) =>
  p.availability === 0 && p.status !== "Out" && p.play_chance != null ? `Not expected to play${p.status_reason ? `, ${shortReason(p.status_reason)}` : ""}` : p.status_reason ? shortReason(p.status_reason) : p.missed_games ? `Missed the last ${p.missed_games === 1 ? "game" : `${p.missed_games >= 10 ? "10 or more" : p.missed_games} games`}` : "On the injury report";
