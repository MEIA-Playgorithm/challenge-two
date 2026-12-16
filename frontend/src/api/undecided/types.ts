// No algorithm chosen yet: the chance to play and the player roles. Decide one, or remove the item.

// Not decided: the chance that a player plays (the mock uses logistic regression on the injury report).
// The availability part of GamePlayer. Pages: Predict, Plan, Season (Prediction errors).
export type PlayerAvailability = { availability: number };

// Not decided: the role part of GamePlayer (fixed rules on per-36 rates in the mock). Page: Models (Player roles).
export type PlayerRole = { role: string | null };

// Not decided: the availability error of one game. Page: Season (Prediction errors).
export type AvailabilityErrors = { hits: number; total: number; played: number };

// Not decided: the roles of the players. Page: Models (Player roles).
export type PlayerRoles = {
  roles: { role: string; centre: Record<string, number> }[];
  players: { player_id: string; name: string; role: string; x: number; y: number }[];
};

// Not decided: the availability summary of one game. Part of GameRead. Page: Plan (Matchup).
export type GameAvailability = { likely: number; listed: number; out: string[] };
