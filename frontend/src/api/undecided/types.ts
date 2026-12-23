// No algorithm chosen yet: the player roles. Decide one, or remove the item.

// Not decided: the role part of GamePlayer (fixed rules on per-36 rates in the mock). Page: Models (Player roles).
export type PlayerRole = { role: string | null };

// Not decided: the roles of the players. Page: Models (Player roles).
export type PlayerRoles = {
  roles: { role: string; centre: Record<string, number> }[];
  players: { player_id: string; name: string; role: string; x: number; y: number }[];
};
