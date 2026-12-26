import type { CBA, TradeData, Team, Player, PickAsset } from './types.ts'

// Cap room and luxury tax use the cap charge. Aprons also include incentives.
// Analyzed offers transfer cap hits while retaining any unallocated team bonuses.
export function apronPay(t: Team, pay = t.payroll) {
  return pay + ((t.apronPayroll ?? t.payroll) - t.payroll)
}
export function hardLimit(t: Team, cba: CBA) {
  return t.hardCap === 1 ? cba.apron1 : t.hardCap === 2 ? cba.apron2 : undefined
}
export function salaryTier(t: Team, cba: CBA, pay = t.payroll) {
  const apron = apronPay(t, pay)
  return apron > cba.apron2 ? 4 : apron > cba.apron1 ? 3 : pay > cba.tax ? 2 : pay >= cba.cap ? 1 : 0
}
export function crossingCost(t: Team, cba: CBA, pay: number) {
  const tier = salaryTier(t, cba, pay)
  return tier <= salaryTier(t, cba) ? 0 : tier === 4 ? 8 : tier === 3 ? 5 : tier === 2 ? 3 : 0
}
export const fmtM = (v: number) =>
  (v < 0 ? '-' : '') + '$' + (Math.abs(v) / 1e6).toFixed(1) + 'M'
export function maxIncomingAllowed(
  payroll: number,
  outSal: number,
  _nOut: number,
  cba: CBA,
  apronPayroll = payroll,
) {
  // CBA VII §6(j)(1)–(3). The expanded allowance tracks the 2023–24 cap.
  const room = payroll < cba.cap ? cba.cap - payroll + outSal + 250_000 : 0
  if (outSal <= 0) return room
  const buffer = 7_500_000 * cba.cap / 136_021_000
  const expanded = Math.max(
    Math.min(outSal * 2 + 250_000, outSal + buffer),
    outSal * 1.25 + 250_000,
  )
  const space = Math.max(0, cba.apron1 - apronPayroll)
  return Math.floor(Math.max(room, Math.min(expanded, outSal + space)))
}

// Above apron 2 each outgoing contract provides a separate exception.
// One exception may absorb multiple whole contracts, but cannot be pooled.
function fitsSeparately(outP: readonly Player[], inP: readonly Player[]) {
  const slots = outP.map(tradeSalary)
  const incoming = inP.map(tradeSalary).sort((a,b) => b - a)
  const place = (i: number): boolean => {
    if (i === incoming.length) return true
    const seen = new Set<number>()
    for (let j = 0; j < slots.length; j++) {
      if (slots[j] < incoming[i] || seen.has(slots[j])) continue
      seen.add(slots[j])
      slots[j] -= incoming[i]
      if (place(i + 1)) return true
      slots[j] += incoming[i]
    }
    return false
  }
  return place(0)
}
export const tradeSalary = (p: Player) => p.twoWay ? 0 : p.sal
const money = (x: number) => '$' + Math.ceil(x).toLocaleString('en-US')

export function checkStepien(
  D: TradeData,
  teamAbbr: string,
  outPickIds: ReadonlySet<string>,
  incoming: readonly PickAsset[] = [],
) {
  const firsts = (D.teams[teamAbbr]?.picks?.firsts || []).filter(p => !p.conditional)
  const before = new Set(firsts.map(p => p.year))
  const yrs = new Set(firsts.filter(p => !outPickIds.has(p.id)).map(p => p.year))
  for (const pick of incoming)
    if (pick.round === 1 && !pick.conditional) yrs.add(pick.year)
  const firstYear = Number(D.cba.season?.slice(0, 4) ?? 2026) + 1
  for (let y = firstYear; y < firstYear + 6; y++) {
    if ((before.has(y) || before.has(y + 1)) && !yrs.has(y) && !yrs.has(y + 1))
      return {
        ok: false,
        code: 'consecutive' as const,
        year: y,
        msg: `${y}、${y + 1} 連續兩年都沒有保證首輪籤，不能這樣送`,
      }
  }
  return { ok: true, code: 'clear' as const, msg: '未新增連續兩年首輪空缺' }
}
export function checkRules(
  D: TradeData,
  abbr: string,
  outP: readonly Player[],
  inP: readonly Player[],
  outPk: readonly PickAsset[],
  inPk: readonly PickAsset[] = [],
) {
  const t = D.teams[abbr],
    cba = D.cba
  const outSal = outP.reduce((s, p) => s + tradeSalary(p), 0)
  const inSal = inP.reduce((s, p) => s + tradeSalary(p), 0)
  const netSal = inSal - outSal
  const postPay = t.payroll + netSal
  const apron = apronPay(t)
  const postApron = apron + netSal
  const limit = hardLimit(t, cba)
  const hardBlocked = limit != null && postApron > limit
  const matching = maxIncomingAllowed(t.payroll, outSal, outP.length, cba, apron)
  const maxIn = limit == null ? matching : Math.max(0, Math.min(matching, outSal + limit - apron))

  const aggregation = postApron > cba.apron2 && outP.length >= 2 &&
    inSal <= maxIn && !fitsSeparately(outP, inP)
  const salOk = inSal <= maxIn && !aggregation && !hardBlocked
  let salMsg = '', salFix = ''
  if (hardBlocked) {
    const name = t.hardCap === 1 ? '第一土豪線' : '第二土豪線'
    salMsg = `交易後超過${name}硬上限 ${money(postApron - limit)}，最多收 ${money(maxIn)}`
    salFix = `${abbr} 受${name}硬上限限制，收進薪資至少減少 ${money(Math.max(postApron - limit, inSal - maxIn))}`
  } else if (aggregation) {
    salMsg = `超過第二土豪線 ${money(postApron - cba.apron2)}，每筆收進合約都須能單獨配平，不能合併送出薪資`
    salFix = `${abbr} 改換較小合約，或把交易後土豪線計薪降至 ${money(cba.apron2)}`
  } else if (salOk) {
    salMsg = inSal
      ? `收進 ${fmtM(inSal)}，上限 ${fmtM(maxIn)}，沒問題`
      : '沒有收進薪資'
  } else {
    const reason = postApron > cba.apron1 && maxIn === outSal + Math.max(0, cba.apron1 - apron)
      ? '超過第一土豪線不能增加薪資' : '超過配平額度'
    salMsg = `${reason}，最多收 ${money(maxIn)}`
    salFix = `${abbr} 收進薪資至少減少 ${money(inSal - maxIn)}，或改送更高薪的球員`
  }

  // The feed caps rosterCount at 15 and assigns placeholder salaries to
  // unverified deals. Enumerate possible two-way counts without assigning
  // a specific player to a two-way slot solely because their salary is estimated.
  const uncertain = (p: Player) => p.twoWay === undefined && p.salEst
  const knownTwo = (ps: readonly Player[]) => ps.filter(p => p.twoWay).length
  // Reconstruct the feed’s truncated count, preserving explicit vacancies
  // when an independent count differs from the display list.
  const capped = t.rosterCount === cba.maxRoster
  // A verified roster also counts contracts without a current OVR.
  const verified = t.twoWayCount != null
  const two = t.twoWayCount ?? knownTwo(t.players)
  const uncertainCount = t.players.filter(uncertain).length
  // An inconsistent legacy list cannot establish more than 15 guaranteed
  // standard deals. Use the supplied count and flag the discrepancy.
  const inconsistent = !verified && capped &&
    t.players.length - two - Math.min(uncertainCount, 3 - two) > cba.maxRoster
  const fromList = !verified && !inconsistent && (capped || (t.rosterCount < cba.maxRoster && t.rosterCount === t.players.length))
  const unknown = fromList ? uncertainCount : 0
  const outUnknown = Math.min(unknown, outP.filter(uncertain).length)
  const inUnknown = inP.filter(uncertain).length
  const roster = fromList && t.players.length >= t.rosterCount ? t.players.length - two : t.rosterCount
  const minTwo = Math.max(0, roster - cba.maxRoster)
  const maxTwo = Math.max(0, Math.min(unknown, 3 - two))
  const anomaly = inconsistent || two > 3 || minTwo > maxTwo || roster < 12 ||
    (!verified && (t.players.length < t.rosterCount || (!capped && t.players.length !== roster + two)))
  const totalAfter = roster + two - outP.length + inP.length
  const fixedTwo = two - knownTwo(outP) + knownTwo(inP)
  const fewestTwo = fixedTwo + Math.max(0, Math.min(minTwo, maxTwo) - outUnknown)
  const mostTwo = fixedTwo + Math.min(unknown - outUnknown, maxTwo) + Math.min(inUnknown, Math.max(0, 3 - knownTwo(inP)))
  const low = totalAfter - mostTwo
  const postRoster = totalAfter - fewestTwo
  const over = Math.max(low - cba.maxRoster, fewestTwo - 3, totalAfter - cba.maxRoster - 3)
  const rosOk = over <= 0 && postRoster >= 12
  const rosWarn = rosOk && (low < cba.minRoster || anomaly || low !== postRoster ||
    mostTwo > 3 || outP.some(uncertain) || !!inUnknown)
  const count = low === postRoster ? String(low) : `${low}–${postRoster}`
  const twoCount = fewestTwo === mostTwo ? String(fewestTwo) : `${fewestTwo}–${mostTwo}`
  const rosMsg = (anomaly ? '原名單異常，需核對。' : '') +
    (verified && !inUnknown
      ? `交易後標準約 ${postRoster}/${cba.maxRoster} 人，雙向 ${fixedTwo}/3 人`
      : unknown || two || inUnknown || fixedTwo
      ? `交易後標準約估計 ${count} 人，雙向 ${twoCount} 人（上限 3）`
      : `交易後 ${postRoster} 人`)
  const rosFix = over > 0
    ? `${abbr} 交易前先清出 ${over} 個${fewestTwo > 3 ? '雙向' : '標準'}名額，或減少收進人數`
    : postRoster < 12
      ? `${abbr} 須先補 ${12 - postRoster} 人至 12 人，再限期補到 14 人`
      : postRoster > cba.maxRoster || mostTwo > 3
        ? `先核對合約，超額時須先清出名額（標準最多 15、雙向最多 3）`
        : low < cba.minRoster
          ? `${low < 12 ? '未滿 12 人須先補足。' : ''}12–13 人可暫缺，連續最多 14 天、整季共 28 天，限期補到 14 人`
          : rosWarn ? '先核對標準與雙向合約名額' : ''

  const stp = outPk.some((x) => x.round === 1)
    ? checkStepien(D, abbr, new Set(outPk.map((x) => x.id)), inPk)
    : { ok: true, code: 'none' as const, msg: '沒有送出首輪籤' }
  return {
    abbr,
    outSal,
    inSal,
    netSal,
    postPay,
    maxIn,
    salOk,
    salMsg,
    salFix,
    rosOk,
    rosWarn,
    rosMsg,
    rosFix,
    postRoster,
    stpOk: stp.ok,
    stpMsg: stp.msg,
    stpFix: stp.ok ? '' : `${abbr} 保留或收回其中一年首輪籤`,
    allOk: salOk && rosOk && stp.ok,
    salaryCode: hardBlocked ? ('hardCap' as const) : aggregation
      ? ('aggregation' as const)
      : salOk
        ? ('ok' as const)
        : ('over' as const),
    rosterCode:
      over > 0
        ? ('over' as const)
        : postRoster < 12
          ? ('under' as const)
          : rosWarn
            ? ('warning' as const)
            : ('ok' as const),
    stepienCode: stp.code,
    missingYear: stp.code === 'consecutive' ? stp.year : null,
  }
}
