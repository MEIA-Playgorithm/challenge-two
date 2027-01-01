// Ridge/forest report families. Page: Models, Player report and Starting fives.
export type ReportCandidate = {
  name: string;
  validation: Record<string, number>;
  test: Record<string, number>;
};
export type ReportEvidence = {
  selected: string;
  selection_metric: string;
  candidates: ReportCandidate[];
  coverage?: { season_start: number; accepted: number; excluded: number }[];
  coefficients?: { feature: string; value: number }[];
  training_last_day?: string;
  training_last_season?: number;
  scope?: string;
};
export type ReportModel = {
  name: string;
  algorithm: string;
  version: number;
  active: boolean;
  rows: Record<string, number>;
  first_season: number;
  validation_season: number;
  test_season: number;
  evidence: { target: string; production?: ReportEvidence; lineups?: ReportEvidence }[];
};
export type ReportFamily = "player_production" | "starting_fives";
// The starting-five coefficients (ridge) with the names of the players. Page: Models, Starting fives.
export type RankedPlayer = { player_id: string; name: string; coefficient: number };
export type LineupRanking = { model_version: number; last_season: number; players: number; highest: RankedPlayer[]; lowest: RankedPlayer[] };
