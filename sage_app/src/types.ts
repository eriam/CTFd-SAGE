export interface ScoreboardState {
  ctfd_url: string;
  api_token: string;
  refresh_interval: number;
  last_updated: string;
  mode: "global" | "team";
  team_id?: number;
}

export interface TeamScore {
  rank: number;
  team_id: number;
  name: string;
  score: number;
  solves: number;
}

export interface TeamSolve {
  challenge: string;
  category: string;
  value: number;
  user: string;
  date: string | null;
}
