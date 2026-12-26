export type Attributes = Record<string, number>
export interface Player {
  id: string
  name: string
  pg: string
  age: number
  sal: number
  salEst?: boolean
  twoWay?: boolean
  yrs: number
  ovr: number
  mpg: number
  tv: number
  attrs: Attributes
  tvBreak?: { contract: number }
}
export interface PickAsset {
  id: string
  year: number
  round: number
  prot?: string
  orig?: string
  sourceLabel?: string
  swap?: boolean
  locked?: string
  conditional?: boolean
  tv: number
}
export interface CBA {
  season?: string
  cap: number
  tax: number
  apron1: number
  apron2: number
  maxRoster: number
  minRoster: number
}
export interface RecordStats {
  w?: number
  l?: number
  predWins?: number | null
}
export interface Team extends RecordStats {
  abbr: string
  payroll: number
  apronPayroll?: number
  hardCap?: 0 | 1 | 2
  rosterCount: number
  twoWayCount?: number
  ovr: number
  attrs: Attributes
  players: Player[]
  picks: {
    firsts: PickAsset[]
    seconds: PickAsset[]
    firstCount?: number
    secondCount?: number
    outgoing?: { year: number; round: number; note: string; prot?: string }[]
  }
  needs?: { attrs?: string[]; pos?: string }
}
export interface FeaturedTrade {
  teamA: string
  teamB: string
  aOutPlayers: string[]
  bOutPlayers: string[]
  aOutPicks?: (PickAsset | string)[]
  bOutPicks?: PickAsset[]
}
export interface TradeData {
  picksAsOf?: string
  teams: Record<string, Team>
  cba: CBA
  rotWeights?: number[]
  featuredTrade?: FeaturedTrade | null
}
export interface Offer {
  teamA: string
  aPlayers: Iterable<string>
  aPicks: Iterable<string>
}
export interface Selection extends Offer {
  teamB: string
  bPlayers: Iterable<string>
  bPicks: Iterable<string>
}
export interface MatchOptions extends Offer {
  amPos: string
  amNeed: string
  amPicks: boolean
}
export interface Impact {
  dOvr: number
  dAttrs: Attributes
  netSal: number
  postPay: number
  netTv: number
}
export type MotiveCode =
  'upgrade' | 'needs' | 'savings' | 'picks' | 'youth' | 'contract'
export type Level = 'yes' | 'maybe' | 'no'
