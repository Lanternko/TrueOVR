import test from 'node:test'
import assert from 'node:assert/strict'
import fixture from './golden-fixtures.json' with { type: 'json' }
import {
  maxIncomingAllowed,
  evaluateSide,
  evalBoth,
  isRebuilding,
  starVeto,
  tradeWill,
  runAutoMatch,
  pickBundleForGap,
  rewind,
  unrewind,
} from '../index.ts'
import type { TradeData, Team } from '../types.ts'

function freeze(value: unknown) {
  if (value && typeof value === 'object') {
    Object.freeze(value)
    Object.values(value).forEach(freeze)
  }
}
freeze(fixture)
const D: TradeData = fixture.D
function withTeam(team: Partial<Team>): TradeData {
  return { ...D, teams: { ...D.teams, BOS: { ...D.teams.BOS, ...team } } }
}
// Only remove fields added for the UI. JSON represents -0 as 0.
const added = new Set([
  'salaryCode',
  'rosterCode',
  'stepienCode',
  'missingYear',
  'codes',
  'vetoId',
  'errorCode',
])
function compare(actual: unknown, expected: unknown) {
  const normalized = JSON.stringify(actual, (k, v: unknown) => {
    if (typeof v === 'number') assert.ok(Number.isFinite(v))
    return added.has(k) ? undefined : v
  })
  assert.deepStrictEqual(JSON.parse(normalized), expected)
}
for (const {
  args: [pay, out],
  result,
} of fixture.salary)
  test(`薪資 ${pay} / ${out}`, () =>
    assert.equal(maxIncomingAllowed(pay, out, 1, D.cba), result))

for (const [i, { team, args, result }] of fixture.sides.entries())
  test(`名單、打包、輪替與 Stepien #${i + 1} ${result.postRoster} 人 ${result.stpMsg}`, () => {
    const data = withTeam(team as unknown as Partial<Team>)
    compare(evaluateSide(data, 'BOS', ...(args as unknown as SideArgs)), result)
  })
type SideArgs =
  Parameters<typeof evaluateSide> extends [TradeData, string, ...infer A]
    ? A
    : never
type WillArgs =
  Parameters<typeof tradeWill> extends [TradeData, string, ...infer A]
    ? A
    : never

for (const { predWins, w, l, result } of fixture.rebuilding)
  test(`重建 ${predWins} / ${w}-${l}`, () =>
    assert.equal(isRebuilding({ predWins, w, l }), result))

for (const { gap, result } of fixture.veto)
  test(`球星否決 ${gap}`, () => {
    const star = D.teams.BOS.players[0]
    compare(
      starVeto(D, 'BOS', [star], [{ ...star, ovr: star.ovr - gap }]),
      result,
    )
  })
for (const { team, args, result } of fixture.wills)
  test(`意願 ${result.score} ${result.why}`, () =>
    compare(
      tradeWill(withTeam(team), 'BOS', ...(args as unknown as WillArgs)),
      result,
    ))
for (const { gap, result } of fixture.bundles)
  test(`補籤 ${gap}`, () => compare(pickBundleForGap(D, 'OKC', gap), result))
for (const { input, result } of fixture.trades)
  test(`交易 ${input.teamA}-${input.teamB} ${input.aPlayers.join('+')}`, () =>
    compare(evalBoth(D, input), result))
for (const { input, result } of fixture.auto)
  test(`配對 ${input.teamA} ${input.amPos} ${input.amNeed} ${input.amPicks}`, () =>
    compare(runAutoMatch(D, input), result))
test('焦點交易名單、重算與還原', () => {
  const state = rewind(D)
  const { teamA, teamB } = fixture.D.featuredTrade
  compare(state.data.teams[teamA], fixture.featured.A)
  compare(state.data.teams[teamB], fixture.featured.B)
  assert.ok(state.selection)
  compare(evalBoth(state.data, state.selection!), fixture.featured.result)
  assert.deepStrictEqual(unrewind(state), D)
})
