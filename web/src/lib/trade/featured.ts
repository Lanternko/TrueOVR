import { tradeSalary } from './rules.ts'
import type { TradeData, Team, Selection } from './types.ts'
import { evaluateSide } from './evaluate.ts'
export interface FeaturedState {
  data: TradeData
  original: TradeData
  selection: Selection | null
}
export function rewind(original: TradeData): FeaturedState {
  const ft = original.featuredTrade
  if (!ft) return { data: original, original, selection: null }
  const A = structuredClone(original.teams[ft.teamA]),
    B = structuredClone(original.teams[ft.teamB])
  const D = {
    ...original,
    teams: { ...original.teams, [ft.teamA]: A, [ft.teamB]: B },
  }
  const move = (id: string, from: Team, to: Team) => {
    const i = from.players.findIndex((p) => p.id === id)
    if (i < 0) return
    const [p] = from.players.splice(i, 1)
    to.players.push(p)
    from.payroll -= tradeSalary(p)
    to.payroll += tradeSalary(p)
    if (from.apronPayroll != null) from.apronPayroll -= tradeSalary(p)
    if (to.apronPayroll != null) to.apronPayroll += tradeSalary(p)
    if (!p.twoWay) {
      from.rosterCount--
      to.rosterCount++
    } else {
      if (from.twoWayCount != null) from.twoWayCount--
      if (to.twoWayCount != null) to.twoWayCount++
    }
  }
  for (const id of ft.aOutPlayers) move(id, B, A)
  for (const id of ft.bOutPlayers) move(id, A, B)
  for (const pk of [...(ft.bOutPicks || [])]) {
    const key = pk.round === 1 ? 'firsts' : 'seconds'
    A.picks[key] = A.picks[key].filter((x) => x.id !== pk.id)
    if (!B.picks[key].some((x) => x.id === pk.id)) B.picks[key].push(pk)
  }
  for (const t of [A, B]) {
    t.players.sort((a, b) => b.ovr - a.ovr)
    for (const k of ['firsts', 'seconds'] as const)
      t.picks[k].sort((a, b) => a.year - b.year || b.tv - a.tv)
    t.picks.firstCount = t.picks.firsts.length
    t.picks.secondCount = t.picks.seconds.length
    const e = evaluateSide(D, t.abbr, [], [], [], []) // 交易前的球隊總評與能力（同一套輪替算法）
    t.ovr = +(t.ovr + e.dOvr).toFixed(1)
    for (const k in e.dAttrs)
      t.attrs[k] = +(t.attrs[k] + e.dAttrs[k]).toFixed(1)
  }
  return {
    data: D,
    original,
    selection: {
      teamA: ft.teamA,
      teamB: ft.teamB,
      aPlayers: [...ft.aOutPlayers],
      bPlayers: [...ft.bOutPlayers],
      aPicks: (ft.aOutPicks ?? []).map((x) =>
        typeof x === 'string' ? x : x.id,
      ),
      bPicks: (ft.bOutPicks ?? []).map((x) => x.id),
    },
  }
}
export function unrewind({ original }: FeaturedState): TradeData {
  return { ...original }
}
