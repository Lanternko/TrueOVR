import type {
  TradeData,
  Player,
  PickAsset,
  RecordStats,
  Impact,
  Selection,
  MotiveCode,
  Level,
  Attributes,
} from './types.ts'
import { checkRules, crossingCost, fmtM, salaryTier } from './rules.ts'
const ATTR_ZH: Record<string, string> = {
  outside: '外線',
  inside: '內線',
  handle: '持球',
  play: '組織',
  perim: '外防',
  rim: '護框',
  reb: '籃板',
}
const sgn = (v: number, d = 1) =>
  (v > 0 ? '+' : v < 0 ? '−' : '±') + Math.abs(v).toFixed(d)
const f1 = (v: number) => (+v).toFixed(1)
export function selectAssets(
  D: TradeData,
  abbr: string,
  players: Iterable<string>,
  picks: Iterable<string>,
) {
  const t = D.teams[abbr],
    assets = t?.picks
  const pool = assets ? [...assets.firsts, ...assets.seconds] : []
  return {
    abbr,
    p: [...new Set(players)]
      .map((id) => t?.players.find((p) => p.id === id))
      .filter((p) => p !== undefined),
    k: [...new Set(picks)]
      .map((id) => pool.find((p) => p.id === id && !p.locked))
      .filter((p) => p !== undefined),
  }
}
export function evaluateSide(
  D: TradeData,
  abbr: string,
  outP: readonly Player[],
  inP: readonly Player[],
  outPk: readonly PickAsset[],
  inPk: readonly PickAsset[],
) {
  const t = D.teams[abbr]
  const rules = checkRules(D, abbr, outP, inP, outPk, inPk)
  // 交易後固定 240 分鐘 10 人輪替槽位重算總評與各項能力（與 build_trade_data.py 同源，消除辛普森悖論）
  const outIds = new Set(outP.map((p) => p.id))
  const nextPlist = [
    ...t.players.filter((p) => !outIds.has(p.id)),
    ...inP,
  ].sort((a, b) => b.ovr - a.ovr || b.mpg - a.mpg)
  const rot = nextPlist.filter((p) => p.mpg >= 4).slice(0, 10)
  const useRot = rot.length ? rot : nextPlist.slice(0, 10)
  const rotW = D.rotWeights || [34, 32, 30, 28, 26, 22, 20, 18, 16, 14]
  let tw = 0,
    wOvr = 0
  for (let i = 0; i < useRot.length; i++) {
    const w = rotW[i] || 10
    tw += w
    wOvr += useRot[i].ovr * w
  }
  const nextOvr = wOvr / (tw || 1)
  const dAttrs: Attributes = {}
  for (const k of Object.keys(t.attrs)) {
    let wv = 0
    for (let i = 0; i < useRot.length; i++) {
      const w = rotW[i] || 10
      wv += (useRot[i].attrs[k] || 65) * w
    }
    const nv = wv / (tw || 1)
    dAttrs[k] = +(nv - t.attrs[k]).toFixed(1)
  }

  const outTvP = outP.reduce((s, p) => s + p.tv, 0),
    outTvPk = outPk.reduce((s, x) => s + x.tv, 0)
  const inTvP = inP.reduce((s, p) => s + p.tv, 0),
    inTvPk = inPk.reduce((s, x) => s + x.tv, 0)
  return {
    ...rules,
    dOvr: +(nextOvr - t.ovr).toFixed(1),
    dAttrs,
    outTv: +(outTvP + outTvPk).toFixed(1),
    inTv: +(inTvP + inTvPk).toFixed(1),
    inTvP: +inTvP.toFixed(1),
    inTvPk: +inTvPk.toFixed(1),
    netTv: +(inTvP + inTvPk - (outTvP + outTvPk)).toFixed(1),
  }
}
export type Evaluation = ReturnType<typeof evaluateSide>
/* 重建隊：預測勝場不到 38 場，且目前勝率不到 45%（剛開季或傷兵導致預測偏低的勝率隊不算） */
export function isRebuilding(t: RecordStats) {
  const gp = (t.w || 0) + (t.l || 0)
  const winPct = gp ? (t.w || 0) / gp : 0.5
  return (t.predWins ?? 41) < 38 && winPct < 0.45
}

/* 不賣頭號球星：非重建隊送出隊上總評前 2 名，換回的最佳球員總評又低 5 分以上，直接不會同意（2026-12-15） */
export function starVeto(
  D: TradeData,
  abbr: string,
  outP: readonly Player[],
  inP: readonly Player[],
) {
  const t = D.teams[abbr]
  if (isRebuilding(t) || !outP.length) return null
  const top2 = [...(t.players || [])]
    .sort((a, b) => b.ovr - a.ovr || b.mpg - a.mpg)
    .slice(0, 2)
  const star = outP
    .filter((p) => top2.some((x) => x.id === p.id))
    .sort((a, b) => b.ovr - a.ovr)[0]
  if (!star) return null
  const bestIn = inP.length ? Math.max(...inP.map((p) => p.ovr)) : 0
  return bestIn < star.ovr - 5 - 1e-6 ? star : null // 1e-6：避免 64.4−5=59.400000000000006 這類浮點誤差在剛好低 5 分時誤擋
}

/* 評估單隊做這筆交易的實質動機（用來過濾「雙輸／無意義互換」並顯示理由） */
export function tradeMotives(
  D: TradeData,
  abbr: string,
  ev: Impact,
  outP: readonly Player[],
  inP: readonly Player[],
  outPk: readonly PickAsset[],
  inPk: readonly PickAsset[],
) {
  const t = D.teams[abbr],
    cba = D.cba
  const tags: string[] = [],
    codes: MotiveCode[] = []
  let score = 0

  // 1. 戰力升級
  if (ev.dOvr >= 0.3) {
    score += Math.min(28, ev.dOvr * 9)
    codes.push('upgrade')
    tags.push(`總評 ${sgn(ev.dOvr)}`)
  }

  // 2. 補強短板屬性（需在總評不掉太多的前提下）
  const needHits = (t.needs?.attrs || []).filter(
    (k) => (ev.dAttrs[k] || 0) >= 1.2,
  )
  if (needHits.length && ev.dOvr >= -0.2) {
    const gain = needHits.reduce((s, k) => s + (ev.dAttrs[k] || 0), 0)
    score += Math.min(14, gain * 2.5)
    codes.push('needs')
    tags.push('補' + needHits.map((k) => ATTR_ZH[k]).join('、'))
  }

  // 3. 省薪／降土豪線／避稅
  const tier = salaryTier(t, cba)
  const taxPressure = tier === 4 ? 1.6 : tier === 3 ? 1.35 : tier === 2 ? 1.15 : 0.7
  if (ev.netSal <= -4_000_000) {
    const savedM = -ev.netSal / 1e6
    const after = salaryTier(t, cba, ev.postPay)
    const dropApron2 = tier === 4 && after < 4
    const dropApron1 = tier >= 3 && after < 3
    const dropTax = tier >= 2 && after < 2
    score += Math.min(
      22,
      savedM * 0.75 * taxPressure +
        (dropApron2 ? 10 : dropApron1 ? 7 : dropTax ? 5 : 0),
    )
    codes.push('savings')
    tags.push(
      dropApron2
        ? `脫離二線 省${fmtM(-ev.netSal)}`
        : dropApron1
          ? `脫離一線 省${fmtM(-ev.netSal)}`
          : `省薪 ${fmtM(-ev.netSal)}`,
    )
  }

  // 4. 淨收選秀權（含首輪／次輪）
  // 籤的價值已算進交易價值淨值（tradeWill 第 1 項），這裡只給重建隊一點「想要籤」的額外動機，其他球隊只列理由不加分（2026-12-15）
  const netPkTv =
    inPk.reduce((s, x) => s + x.tv, 0) - outPk.reduce((s, x) => s + x.tv, 0)
  if (netPkTv >= 2.5) {
    const inR1 = inPk.filter((x) => x.round === 1).length,
      inR2 = inPk.filter((x) => x.round === 2).length
    if (isRebuilding(t)) score += Math.min(10, netPkTv * 0.25)
    const pkTxt = [inR1 ? `${inR1}首輪` : '', inR2 ? `${inR2}次輪` : '']
      .filter(Boolean)
      .join('+')
    codes.push('picks')
    tags.push(pkTxt ? `收 ${pkTxt}` : `收選秀權 +${f1(netPkTv)}`)
  }

  // 5. 陣容年輕化（換回明顯更年輕且有輪替實力的主力）
  const outCore = outP.filter((p) => p.ovr >= 66),
    inCore = inP.filter((p) => p.ovr >= 66)
  if (outCore.length && inCore.length) {
    const outAge = outCore.reduce((s, p) => s + p.age, 0) / outCore.length
    const inAge = inCore.reduce((s, p) => s + p.age, 0) / inCore.length
    if (
      outAge - inAge >= 2.5 &&
      inCore.some((p) => p.age <= 25.5 && p.ovr >= 70)
    ) {
      score += Math.min(14, (outAge - inAge) * 2.0)
      codes.push('youth')
      tags.push('年輕化')
    }
  }

  // 6. 甩掉多年負資產大合約
  const outBad = outP.reduce(
    (s, p) =>
      s +
      (p.yrs >= 2 && (p.tvBreak?.contract || 0) <= -6
        ? -(p.tvBreak?.contract ?? 0)
        : 0),
    0,
  )
  const inBad = inP.reduce(
    (s, p) =>
      s +
      (p.yrs >= 2 && (p.tvBreak?.contract || 0) <= -6
        ? -(p.tvBreak?.contract ?? 0)
        : 0),
    0,
  )
  if (outBad - inBad >= 6 && !codes.includes('savings')) {
    score += Math.min(12, (outBad - inBad) * 0.6)
    codes.push('contract')
    tags.push('清長約')
  }

  return { score, codes, tags: tags.slice(0, 2) }
}

// Keep the visible points and the auto-match verdict on the same calculation.
export function willBreakdown(
  D: TradeData, abbr: string, ev: Impact, motive: number, veto: boolean,
) {
  const t = D.teams[abbr]
  const tier = salaryTier(t, D.cba, ev.postPay)
  const rate = tier === 4 ? 1.6 : tier === 3 ? 1.2 : tier === 2 ? 0.8 : 0.25
  const value = ev.netTv >= 0
    ? Math.min(ev.netTv, 20) * 0.8
    : -Math.max(0, -ev.netTv - 3) * 1.8
  const strength = ev.dOvr < -0.2 ? ev.dOvr * (isRebuilding(t) ? 4 : 9) : 0
  const salary = ev.netSal >= 2_000_000 ? -(ev.netSal / 1e6) * rate : 0
  const crossing = -crossingCost(t, D.cba, ev.postPay)
  const subtotal = motive + value + strength + salary + crossing
  const score = veto ? Math.min(subtotal, -12) : subtotal
  return { score, parts: {
    補強動機: motive, 資產價差: value, 戰力下滑: strength,
    增加薪資: salary, 跨過薪資線: crossing, 核心球員否決: score - subtotal,
  } }
}

/* 綜合意願：以 tradeMotives 的正面動機為底，再扣價值吃虧、戰力退步、多付薪資／越線，給出「會同意／考慮中／不會同意」＋一句理由。
   判定面板與自動配對用同一套，避免兩套標準打架。 */
export function tradeWill(
  D: TradeData,
  abbr: string,
  ev: Impact,
  outP: readonly Player[],
  inP: readonly Player[],
  outPk: readonly PickAsset[],
  inPk: readonly PickAsset[],
) {
  const mot = tradeMotives(D, abbr, ev, outP, inP, outPk, inPk)
  const veto = starVeto(D, abbr, outP, inP)
  const { score: s } = willBreakdown(D, abbr, ev, mot.score, !!veto)
  const level: Level = s >= 6 ? 'yes' : s >= -4 ? 'maybe' : 'no'
  // 理由：總評、薪資、價值，再補一個動機（補短板、收選秀權、年輕化、清長約）
  const bits = []
  if (veto) bits.push(`不賣頭號球星 ${veto.name}`)
  if (Math.abs(ev.dOvr) >= 0.1) bits.push(`總評 ${sgn(ev.dOvr)}`)
  if (ev.netSal <= -1_000_000) bits.push(`省 ${fmtM(-ev.netSal)}`)
  else if (ev.netSal >= 1_000_000) bits.push(`多付 ${fmtM(ev.netSal)}`)
  bits.push(
    Math.abs(ev.netTv) <= 3
      ? '價值持平'
      : ev.netTv > 0
        ? `價值多賺 ${f1(ev.netTv)}`
        : `價值少 ${f1(-ev.netTv)}`,
  )
  const extra = mot.tags.find((x) => !/^總評|^省薪/.test(x))
  if (extra) bits.push(extra.replace(/省\$[\d.]+M/, '').trim())
  return {
    vetoId: veto?.id ?? null,
    level,
    score: s,
    label: { yes: '會同意', maybe: '考慮中', no: '不會同意' }[level],
    why: bits.join(' · '),
    mot,
  }
}
export type Will = ReturnType<typeof tradeWill>
export function legacyCopy(ev: Evaluation, will: Will) {
  return {
    salary: ev.salMsg,
    roster: ev.rosMsg,
    stepien: ev.stpMsg,
    fixes: [ev.salFix, ev.rosFix, ev.stpFix].filter(Boolean),
    label: will.label,
    why: will.why,
    tags: will.mot.tags,
  }
}
export function evalBoth(D: TradeData, st: Selection) {
  const A = selectAssets(D, st.teamA, st.aPlayers, st.aPicks),
    B = selectAssets(D, st.teamB, st.bPlayers, st.bPicks)
  if (!(A.p.length + A.k.length + B.p.length + B.k.length)) return null
  const evA = evaluateSide(D, st.teamA, A.p, B.p, A.k, B.k),
    evB = evaluateSide(D, st.teamB, B.p, A.p, B.k, A.k)
  const willA = tradeWill(D, st.teamA, evA, A.p, B.p, A.k, B.k),
    willB = tradeWill(D, st.teamB, evB, B.p, A.p, B.k, A.k)
  return { evA, evB, willA, willB, ok: evA.allOk && evB.allOk, diff: evA.netTv }
}
