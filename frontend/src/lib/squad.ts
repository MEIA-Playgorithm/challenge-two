import type { GamePlayer } from "../api";

// The app counts on a player from this chance to play. The API does not send the limit: keep it equal to PLAY_CHANCE in
// backend/src/features/usual_rotation.py.
export const PLAYS_FROM = 0.6;

// Few players are left, so the plan also counts on this one, with a chance under the limit. The win model does not.
export const calledUp = (p: GamePlayer) => p.availability > 0 && p.play_chance != null && p.play_chance < PLAYS_FROM;
