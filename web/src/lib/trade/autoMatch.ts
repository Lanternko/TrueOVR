import type { TradeData, Player, PickAsset, MatchOptions } from './types.ts'
import { checkStepien, tradeSalary } from './rules.ts'
import {
  evaluateSide,
  selectAssets,
  tradeMotives,
  tradeWill,
} from './evaluate.ts'
import type { Evaluation } from './evaluate.ts'
export interface Candidate {
  bAbbr: string
  p: Player
  bOutP: Player[]
  bOutPk: PickAsset[]
  extraAP: Player[]
  extraAPk: PickAsset[]
  evA: Evaluation
  evB: Evaluation
  diff: number
  score: number
  motA: ReturnType<typeof tradeMotives>
  motB: ReturnType<typeof tradeMotives>
  matchedNeeds: string[]
}
export interface MatchResult {
  errorCode: 'empty' | 'noMatch' | null
  error: string | null
  targetPos?: string
  targetNeeds?: string[]
  items: Candidate[]
}
/* 幫某隊挑 1～4 支合法選秀權（支援首輪＋次輪混搭，遵守 Stepien Rule）來補齊 gap TV */
export function pickBundleForGap(
  D: TradeData,
  abbr: string,
  gap: number,
  excludeIds: Iterable<string> = [],
  incoming: readonly PickAsset[] = [],
): PickAsset[] {
  if (gap < 1.2) return []
  const t = D.teams[abbr]
  if (!t?.picks) return []
  const ex = new Set(excludeIds || [])
  const r1 = t.picks.firsts
    .filter((x) => !x.locked && !ex.has(x.id))
    .sort((a, b) => b.tv - a.tv)
  const r2 = t.picks.seconds
    .filter((x) => !x.locked && !ex.has(x.id))
    .sort((a, b) => b.tv - a.tv)
  // 每個年份只留最具代表性的幾支加速組合搜尋
  const cand1 = r1.slice(0, 7)
  const cand2 = r2.slice(0, 6)
  const stpOk = (chosen: PickAsset[]) => {
    const fIds = chosen.filter((x) => x.round === 1).map((x) => x.id)
    if (!fIds.length) return true
    return checkStepien(D, abbr, new Set([...ex, ...fIds]), incoming).ok
  }

  let best: PickAsset[] = [],
    bestErr = gap
  const consider = (arr: PickAsset[]) => {
    const sum = arr.reduce((s, x) => s + x.tv, 0)
    // 稍微偏好少支一點的乾淨組合（每多一支微罰 0.25）
    const err = Math.abs(gap - sum) + arr.length * 0.25
    if (err < bestErr && stpOk(arr)) {
      bestErr = err
      best = arr
    }
  }

  // 1 支（首輪或次輪）
  for (const p of cand2) consider([p])
  for (const p of cand1) consider([p])

  // 2 支（2 次輪 / 1 首輪+1 次輪 / 2 首輪）
  for (let i = 0; i < cand2.length; i++)
    for (let j = i + 1; j < cand2.length; j++) consider([cand2[i], cand2[j]])
  if (gap >= 9) {
    for (const p1 of cand1)
      for (const p2 of cand2.slice(0, 4)) consider([p1, p2])
  }
  if (gap >= 16) {
    for (let i = 0; i < cand1.length; i++)
      for (let j = i + 1; j < cand1.length; j++) consider([cand1[i], cand1[j]])
  }

  // 3 支（大球星或中大差價：1 首輪+2 次輪 / 2 首輪+1 次輪 / 3 首輪）
  if (gap >= 15 && cand2.length >= 2) {
    for (const p1 of cand1.slice(0, 5)) consider([p1, cand2[0], cand2[1]])
  }
  if (gap >= 24 && cand1.length >= 2) {
    for (let i = 0; i < Math.min(5, cand1.length); i++) {
      for (let j = i + 1; j < Math.min(5, cand1.length); j++) {
        if (cand2.length) consider([cand1[i], cand1[j], cand2[0]])
        if (cand2.length >= 2)
          consider([cand1[i], cand1[j], cand2[0], cand2[1]])
        for (let k = j + 1; k < Math.min(6, cand1.length); k++) {
          consider([cand1[i], cand1[j], cand1[k]])
          if (gap >= 42 && cand2.length)
            consider([cand1[i], cand1[j], cand1[k], cand2[0]])
        }
      }
    }
  }
  return best
}
export function runAutoMatch(D: TradeData, options: MatchOptions): MatchResult {
  const st = {
    ...options,
    aPlayers: new Set(options.aPlayers),
    aPicks: new Set(options.aPicks),
  }
  const aAbbr = st.teamA,
    tA = D.teams[aAbbr],
    cba = D.cba
  const { p: aBaseP, k: aOutPk } = selectAssets(
    D,
    aAbbr,
    st.aPlayers,
    st.aPicks,
  )
  if (!aBaseP.length && !aOutPk.length) {
    return {
      errorCode: 'empty',
      error: `先在 ${aAbbr} 名單點選想送出的球員，再按「開始配對」。`,
      items: [],
    }
  }
  const hardPos =
    st.amPos === 'G' || st.amPos === 'W' || st.amPos === 'B' ? st.amPos : null
  const prefPos = st.amPos === 'AUTO' ? tA.needs?.pos || 'W' : st.amPos
  const targetNeeds =
    st.amNeed === 'AUTO' ? tA.needs?.attrs || ['outside', 'reb'] : [st.amNeed]
  const baseSal = aBaseP.reduce((s, p) => s + tradeSalary(p), 0)

  // A 隊可自動加掛的邊緣配薪／清格子球員（多換多用：非使用者勾選、TV 較低，最多挑 5 人）
  const aFillers = tA.players
    .filter((p) => !st.aPlayers.has(p.id) && tradeSalary(p) > 0 && p.tv < 14 && p.ovr < 75)
    .sort((a, b) => a.tv - b.tv || a.sal - b.sal)
    .slice(0, 5)
  const aFillersBySal = [...aFillers].sort((a, b) => b.sal - a.sal)

  const cands: Candidate[] = []
  const seenKey = new Set()

  for (const bAbbr of Object.keys(D.teams)) {
    if (bAbbr === aAbbr) continue
    const tB = D.teams[bAbbr]
    const bAll = tB.players.filter((p) => tradeSalary(p) > 0)
    // B 隊主體候選（有一定戰力或較高薪可組包）
    const bPool = bAll
      .filter((p) => p.ovr >= 64 || p.mpg >= 10 || p.sal >= 10_000_000)
      .sort((a, b) => b.tv - a.tv || b.sal - a.sal)
      .slice(0, 11)

    // 產生 B 隊 1 人 / 2 人 / 3 人包裹（多換多＋球星打包）
    const bBundles: Player[][] = []
    // 1 人包
    for (const p of bPool) {
      if (hardPos && p.pg !== hardPos) continue
      bBundles.push([p])
    }
    // 2 人包（主力+主力、主力+配薪）
    for (let i = 0; i < bPool.length; i++) {
      for (let j = i + 1; j < bPool.length; j++) {
        const p1 = bPool[i],
          p2 = bPool[j]
        if (hardPos && p1.pg !== hardPos && p2.pg !== hardPos) continue
        const s2 = tradeSalary(p1) + tradeSalary(p2)
        // 粗略薪資剪枝，避免無效組合
        if (baseSal >= 15_000_000 && s2 < baseSal * 0.55) continue
        if (
          baseSal > 0 &&
          s2 > Math.max(baseSal * 1.45 + 12_000_000, 65_000_000)
        )
          continue
        bBundles.push([p1, p2])
      }
    }
    // 3 人包（針對高薪球員 >= $24M 或 1-2 人難湊薪資的情況）
    if (baseSal >= 24_000_000) {
      const bBySal = [...bPool].sort((a, b) => b.sal - a.sal).slice(0, 9)
      let cnt3 = 0
      for (let i = 0; i < bBySal.length && cnt3 < 45; i++) {
        for (let j = i + 1; j < bBySal.length && cnt3 < 45; j++) {
          for (let k = j + 1; k < bBySal.length && cnt3 < 45; k++) {
            const arr = [bBySal[i], bBySal[j], bBySal[k]]
            if (hardPos && !arr.some((x) => x.pg === hardPos)) continue
            const s3 = arr.reduce((sum, p) => sum + tradeSalary(p), 0)
            if (s3 < baseSal * 0.68 || s3 > baseSal * 1.28 + 10_000_000)
              continue
            bBundles.push(arr)
            cnt3++
          }
        }
      }
    }

    for (const bOutP of bBundles) {
      let aOutP = [...aBaseP],
        extraAP: Player[] = [],
        bOutPk: PickAsset[] = [],
        extraAPk: PickAsset[] = []
      let evA = evaluateSide(D, aAbbr, aOutP, bOutP, aOutPk, bOutPk)
      let evB = evaluateSide(D, bAbbr, bOutP, aOutP, bOutPk, aOutPk)

      // 先試原方案。補人後才依交易後薪資、每份合約及兩隊名額決定是否成立。
      if (!evA.allOk || !evB.allOk) {
        const needDrop = Math.max(0, evA.postRoster - cba.maxRoster)
        if (needDrop > 2 || (!needDrop && evA.salOk)) continue
        const src = evA.salOk ? aFillers : aFillersBySal
        const options = needDrop === 2
          ? src.flatMap((p, i) => src.slice(i + 1).map(q => [p, q]))
          : src.map(p => [p])
        for (const add of options) {
          const outgoing = [...aBaseP, ...add]
          const nextA = evaluateSide(D, aAbbr, outgoing, bOutP, aOutPk, bOutPk)
          if (!nextA.allOk) continue
          const nextB = evaluateSide(D, bAbbr, bOutP, outgoing, bOutPk, aOutPk)
          if (!nextB.allOk) continue
          extraAP = add
          aOutP = outgoing
          evA = nextA
          evB = nextB
          break
        }
        if (!evA.allOk || !evB.allOk) continue
      }

      // 選秀權補差價（支援首輪＋次輪多支組合）
      let diff = evA.inTv - evA.outTv // >0：B 送得多，A 補籤；<0：A 送得多，B 補籤
      if (st.amPicks && Math.abs(diff) >= 1.2) {
        if (diff > 0) {
          const bundle = pickBundleForGap(D, aAbbr, diff, st.aPicks)
          if (bundle.length) {
            extraAPk = bundle
            evA = evaluateSide(
              D,
              aAbbr,
              aOutP,
              bOutP,
              [...aOutPk, ...extraAPk],
              bOutPk,
            )
            evB = evaluateSide(D, bAbbr, bOutP, aOutP, bOutPk, [
              ...aOutPk,
              ...extraAPk,
            ])
            diff = evA.inTv - evA.outTv
          }
        } else {
          const bundle = pickBundleForGap(D, bAbbr, -diff, [], aOutPk)
          if (bundle.length) {
            bOutPk = bundle
            evA = evaluateSide(D, aAbbr, aOutP, bOutP, aOutPk, bOutPk)
            evB = evaluateSide(D, bAbbr, bOutP, aOutP, bOutPk, aOutPk)
            diff = evA.inTv - evA.outTv
          }
        }
      }
      if (!evA.allOk || !evB.allOk) continue

      const absDiff = Math.abs(diff)
      // 價差上限：一般交易 <= 11，大球星多換多可放寬至 14
      const maxGap = baseSal >= 35_000_000 ? 14 : 11
      if (absDiff > maxGap) continue

      // 雙贏動機檢核：過濾「兩邊都變弱、也沒省錢、也沒拿選秀權」的雙輸交易
      const allAPk = [...aOutPk, ...extraAPk]
      const motA = tradeMotives(D, aAbbr, evA, aOutP, bOutP, allAPk, bOutPk)
      const motB = tradeMotives(D, bAbbr, evB, bOutP, aOutP, bOutPk, allAPk)
      if (motA.score <= 0 || motB.score <= 0) continue
      // 和判定面板同一套意願：帶入交易機後任何一方會顯示「不會同意」的方案不推
      if (
        tradeWill(D, aAbbr, evA, aOutP, bOutP, allAPk, bOutPk).level === 'no' ||
        tradeWill(D, bAbbr, evB, bOutP, aOutP, bOutPk, allAPk).level === 'no'
      )
        continue
      // 額外硬防線：若兩邊 OVR 都沒升且都沒省到顯著薪資也沒淨拿選秀權，淘汰
      const anyOvrUp = evA.dOvr >= 0.3 || evB.dOvr >= 0.3
      const anyCapSave = evA.netSal <= -4_000_000 || evB.netSal <= -4_000_000
      const netPkMove = Math.abs(
        bOutPk.reduce((s, x) => s + x.tv, 0) -
          allAPk.reduce((s, x) => s + x.tv, 0),
      )
      if (!anyOvrUp && !anyCapSave && netPkMove < 2.5) continue

      // 綜合評分：價值公平 + 雙贏最低邊（避免單邊被坑） + 需求補強 + 位置加分
      const mainB = [...bOutP].sort((a, b) => b.ovr - a.ovr)[0]
      const needScore = targetNeeds.reduce(
        (s, k) => s + (evA.dAttrs[k] || 0) * 2.5,
        0,
      )
      const posBonus =
        prefPos && prefPos !== 'ALL' && bOutP.some((p) => p.pg === prefPos)
          ? 4
          : 0
      const winWin =
        Math.min(motA.score, motB.score) * 2.4 + (motA.score + motB.score) * 0.7
      const complexityPen = Math.max(0, bOutP.length + extraAP.length - 2) * 1.5
      const score =
        100 - absDiff * 4.2 + winWin + needScore + posBonus - complexityPen

      const key = `${bAbbr}:${bOutP
        .map((x) => x.id)
        .sort()
        .join(',')}:${extraAP
        .map((x) => x.id)
        .sort()
        .join(',')}`
      if (seenKey.has(key)) continue
      seenKey.add(key)

      cands.push({
        bAbbr,
        p: mainB,
        bOutP,
        bOutPk,
        extraAP,
        extraAPk,
        evA,
        evB,
        diff,
        score,
        motA,
        motB,
        matchedNeeds: targetNeeds.filter((k) => (evA.dAttrs[k] || 0) >= 0.8),
      })
    }
  }
  cands.sort((a, b) => b.score - a.score)
  const seen: Record<string, number> = {},
    top: Candidate[] = []
  // 先每隊挑 1 筆最佳方案（最大化對手球隊多樣性），若不足 10 筆再補同隊第 2 筆
  for (const c of cands) {
    if (!seen[c.bAbbr]) {
      seen[c.bAbbr] = 1
      top.push(c)
      if (top.length >= 12) break
    }
  }
  if (top.length < 10) {
    const used = new Set(top)
    for (const c of cands) {
      if (used.has(c) || (seen[c.bAbbr] || 0) >= 2) continue
      seen[c.bAbbr] = (seen[c.bAbbr] || 0) + 1
      top.push(c)
      if (top.length >= 12) break
    }
  }
  return {
    errorCode: top.length ? null : 'noMatch',
    error: top.length
      ? null
      : '找不到合規且雙方都有動機的方案。打開「用選秀權補差價」，或把位置改成「不限」再試。',
    targetPos: prefPos,
    targetNeeds,
    items: top,
  }
}
