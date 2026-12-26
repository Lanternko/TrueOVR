export interface ManifestCore {
  schemaVersion: 2;
  generatedAt: string;
  defaultSeason: string;
  seasons: Record<
    string,
    {
      cardVersion: string;
      ratingsCutoff: string;
      teamsCutoff: string | null;
      tradeCutoff: string | null;
      files: {
        playersIndex: string;
        playersAttrs: string;
        teamsSummary: string | null;
        teamsDetail: string | null;
        statsPlayers?: string;
        trade: string | null;
        patchNotes: string;
      };
    }
  >;
}
export interface ManifestGames {
  schemaVersion: 2;
  generatedAt: string;
  season: string;
  gamesUpdatedAt: string;
  statsCutoff: string;
  latestDate: string;
  files: {
    gamesToday: string;
    gamesAll: string;
    statsPlayers: string;
    boxes: Record<string, string>;
    playerDir: string;
    playerHashMap: string;
  };
}
type N = number | null;
export interface PlayerIndexItem {
  id: string;
  name: string;
  shortName: string;
  teamAbbr: string;
  teamId: string | null;
  pos: string | null;
  ht: N;
  age: N;
  ovr: N;
  ovrRank: N;
  posRank: N;
  off: N;
  def: N;
  dOvr: N;
  gp: N;
  mpg: N;
  pts: N;
  reb: N;
  ast: N;
  tsPct: N;
  injury: { status: string; injury: string; returnDate: string } | null;
  rookie: boolean;
  ratingStatus: "rated" | "unrated";
  headshot: string | null;
  aliases?: string[];
  ey?: N;
}
export type PlayerAttrsDisplay = Record<string, N>;
export type StatLine = Record<string, N>;
export interface Stats extends Partial<
  Record<"avg" | "total" | "per36" | "pct", StatLine>
> {
  advanced?: StatLine;
  [k: string]: StatLine | N | undefined;
}
export interface PlayerStatsRow {
  id: string;
  name: string;
  teamAbbr: string;
  s: Stats;
  l5: Stats;
  l10: Stats;
  attrTips?: PlayerDetail["attrTips"];
}
export interface PlayerGameLog {
  date: string;
  gameId: string;
  opp: string;
  min: N;
  pts: N;
  reb: N;
  ast: N;
  rt: N;
  home: boolean;
  [k: string]: string | N | boolean;
}
export interface AttrTipDetail {
  description?: string;
  rows?: [string, string | number | null, N, N][];
  foot?: string[];
  components?: unknown;
  raw?: unknown;
  posPct?: N;
  [k: string]: unknown;
}
export interface PlayerDetail {
  id: string;
  season: string;
  seasonStats: Stats;
  last5Stats: Stats;
  last10Stats: Stats;
  games: PlayerGameLog[];
  ovrHistory: { d: string; o: number; est?: boolean }[];
  attrTips: Record<string, AttrTipDetail>;
  offDefRank: { offRank: N; defRank: N };
}
export interface TeamModeRating {
  rank: N;
  net: N;
  ortg: N;
  drtg: N;
  offRank: N;
  defRank: N;
}
export interface TeamSummaryItem {
  id: string;
  abbr: string;
  name: string;
  aliases?: string[];
  conf: string;
  wins: N;
  losses: N;
  ppg: N;
  oppPpg: N;
  pointDiff: N;
  nOut: N;
  season: TeamModeRating & { predWins: N };
  today: TeamModeRating;
  full: TeamModeRating;
  attrs: StatLine;
  attrRanks: StatLine;
  attrLeagueAvg: StatLine;
}
export interface RotationPlayer {
  pid: string;
  name: string;
  ovr: N;
  min: N;
}
export interface Game {
  id: string;
  date: string;
  tip?: string;
  score?: { home: number; away: number };
  home: string;
  away: string;
  [k: string]: unknown;
}
export interface TeamDetail {
  rotationFull: RotationPlayer[];
  rotationToday: RotationPlayer[];
  injured: { playerId: string; name: string; status: string }[];
  restored: { pid: string }[];
  leaders: Record<string, { id: string; name: string; value: N }>;
  recentGames: Game[];
  nextGames: Game[];
  actual: unknown;
}
export interface CoreFiles {
  playersIndex: { players: PlayerIndexItem[] };
  playersAttrs: { players: Record<string, PlayerAttrsDisplay> };
  teamsSummary: {
    lgOrtg: N;
    lgDrtg: N;
    injuriesStale: boolean;
    teams: TeamSummaryItem[];
  };
  teamsDetail: { teams: Record<string, TeamDetail> };
  statsPlayers: {
    cutoff: string;
    minGpDefault: number;
    players: PlayerStatsRow[];
  };
  trade: import("../trade/types").TradeData;
  patchNotes: unknown;
}
