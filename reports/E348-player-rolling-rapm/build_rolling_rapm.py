"""Build strictly causal rolling within-season PBP Stint RAPM + shrunk On/Off across 13 seasons.

For every season with `stints.jsonl`:
  - Stints are sorted by `game_date` (from player-games.json).
  - For each unique game_date `d` ascending:
      1) Snapshot RAPM (lam=3000) & shrunk On/Off (k=300) using ONLY stints strictly `< d`.
      2) Attach snapshot to every `(season, gid, pid)` playing on day `d`.
      3) THEN ingest day `d`'s stints into normal equations `XtX, Xty` & On/Off accumulators.
  - Also solves end-of-season RAPM + shrunk On/Off for `E-349` (`season_stint_rapm.json`)
    and `2026-27` post-cutoff snapshot (`latest_2026_27.json`) for live preview.

Outputs:
  - reports/E348-player-rolling-rapm/rolling_rapm_table.npz
  - reports/E348-player-rolling-rapm/latest_2026_27.json
  - reports/E349-team-stint-rapm-loso/season_stint_rapm.json
"""
import csv
import json
import os
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
OUT_E348 = ROOT / 'reports/E348-player-rolling-rapm'
OUT_E349 = ROOT / 'reports/E349-team-stint-rapm-loso'

SEASONS_LIST = [
    '2014-15', '2015-16', '2016-17', '2017-18', '2018-19', '2019-20',
    '2020-21', '2021-22', '2022-23', '2023-24', '2024-25', '2025-26', '2026-27'
]

LAM = 3000.0
K_SHRINK = 300.0


def stint_file(season):
    if season == '2025-26':
        p = ROOT / 'reports/defense-b1/stints.jsonl'
    else:
        p = ROOT / f'reports/defense-seventh/{season}/stints/stints.jsonl'
    return p if p.exists() else None


def pg_file(season):
    if season == '2025-26':
        p = ROOT / 'data/season-source/player-games.json'
    else:
        p = ROOT / f'data/defense-seventh/{season}/player-games.json'
    return p if p.exists() else None


def load_pg_games(season):
    p = pg_file(season)
    if p is None:
        return {}, {}, {}
    d = json.loads(p.read_text(encoding='utf-8'))
    rs = d['data']['resultSets'][0] if 'data' in d else d['resultSets'][0]
    h = {k: i for i, k in enumerate(rs['headers'])}
    gid_to_date = {}
    day_players = defaultdict(list)  # day -> [(gid_int, pid)]
    names = {}
    seen = set()
    for r in rs['rowSet']:
        gid_int = int(str(r[h['GAME_ID']]).lstrip('0') or '0')
        gdate = str(r[h['GAME_DATE']])[:10]
        pid = int(r[h['PLAYER_ID']])
        names[pid] = r[h['PLAYER_NAME']]
        gid_to_date[gid_int] = gdate
        key = (gid_int, pid)
        if key not in seen:
            seen.add(key)
            day_players[gdate].append(key)
    return gid_to_date, day_players, names


def load_stints_by_day(season, gid_to_date):
    sp = stint_file(season)
    if sp is None:
        return {}, set(), 0
    by_day = defaultdict(list)
    pids = set()
    skipped = 0
    with open(sp, encoding='utf-8') as f:
        for line in f:
            s = json.loads(line)
            if s.get('seconds', 0) <= 0 or len(s.get('teams', [])) != 2:
                continue
            gid_int = int(str(s['id']).lstrip('0') or '0')
            gdate = gid_to_date.get(gid_int)
            if gdate is None:
                skipped += 1
                continue
            for d in (0, 1):
                defense = s['teams'][d]
                offense = s['teams'][1 - d]
                poss = float(defense.get('defensivePossessions') or 0.0)
                if poss <= 0.0:
                    continue
                op = [int(x) for x in offense['players']]
                dp = [int(x) for x in defense['players']]
                pts = float(defense['opponent']['points'])
                ot = int(offense['teamId'])
                dt = int(defense['teamId'])
                by_day[gdate].append((gid_int, op, dp, pts, poss, ot, dt))
                pids.update(op)
                pids.update(dp)
    return by_day, pids, skipped


def solve_snapshot(XtX, Xty, lam, P):
    K = 2 * P
    A = XtX.copy()
    idx = np.arange(K)
    A[idx, idx] += lam
    b = np.linalg.solve(A, Xty)
    return b[:P], b[P:K]


def compute_onoff_vec(pids, index, team_acc, on_acc, lg_ortg):
    P = len(pids)
    on_net_s = np.zeros(P, dtype=np.float32)
    onoff_net_s = np.zeros(P, dtype=np.float32)
    on_ortg_rel_s = np.zeros(P, dtype=np.float32)
    on_drtg_rel_s = np.zeros(P, dtype=np.float32)
    on_poss_arr = np.zeros(P, dtype=np.float32)

    # Player can appear on multiple teams (traded): possession-weight across teams
    agg = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])  # w, w*onNet, w*onOffNet, w*onORtgRel, w*onDRtgRel
    for (tid, pid), o in on_acc.items():
        on_op, on_opp, on_dp, on_dpp = o
        on_tot = on_opp + on_dpp
        if on_tot <= 0 or on_opp <= 0 or on_dpp <= 0:
            continue
        t = team_acc[tid]
        off_op = t[0] - on_op
        off_opp = t[1] - on_opp
        off_dp = t[2] - on_dp
        off_dpp = t[3] - on_dpp

        on_ortg = 100.0 * on_op / on_opp
        on_drtg = 100.0 * on_dp / on_dpp
        on_net = on_ortg - on_drtg
        if off_opp > 0 and off_dpp > 0:
            off_net = 100.0 * off_op / off_opp - 100.0 * off_dp / off_dpp
            onoff = on_net - off_net
        else:
            onoff = 0.0

        a = agg[pid]
        a[0] += on_tot
        a[1] += on_tot * on_net
        a[2] += on_tot * onoff
        a[3] += on_tot * (on_ortg - lg_ortg)
        a[4] += on_tot * (lg_ortg - on_drtg)  # positive = better defense

    for pid, a in agg.items():
        i = index.get(pid)
        if i is None or a[0] <= 0:
            continue
        tot = a[0]
        w = tot / (tot + K_SHRINK)
        on_poss_arr[i] = tot
        on_net_s[i] = w * (a[1] / tot)
        onoff_net_s[i] = w * (a[2] / tot)
        on_ortg_rel_s[i] = w * (a[3] / tot)
        on_drtg_rel_s[i] = w * (a[4] / tot)
    return on_net_s, onoff_net_s, on_ortg_rel_s, on_drtg_rel_s, on_poss_arr


def process_season(s_idx, season):
    t0 = time.time()
    gid_to_date, day_players, names = load_pg_games(season)
    by_day, stint_pids, skipped = load_stints_by_day(season, gid_to_date)

    # All pids from both stints and player-games
    pg_pids = {pid for lst in day_players.values() for _, pid in lst}
    all_pids = sorted(stint_pids | pg_pids)
    P = len(all_pids)
    index = {pid: i for i, pid in enumerate(all_pids)}

    rows_s = []
    rows_pid = []
    rows_gid = []
    rows_feats = []  # 8 floats: rapm_O, rapm_D, rapm_net, on_net_s, onoff_net_s, on_ortg_rel_s, on_drtg_rel_s, stint_poss

    if not by_day:
        for day, pairs in sorted(day_players.items()):
            for gid_int, pid in pairs:
                rows_s.append(s_idx)
                rows_pid.append(pid)
                rows_gid.append(gid_int)
                rows_feats.append([0.0] * 8)
        print(f"  {season} (s={s_idx:2d}): NO stints.jsonl -> {len(rows_gid)} zero-filled rows", flush=True)
        return rows_s, rows_pid, rows_gid, rows_feats, {}, names

    K = 2 * P
    XtX = np.zeros((K + 1, K + 1), dtype=np.float64)
    Xty = np.zeros(K + 1, dtype=np.float64)
    stint_poss = np.zeros(P, dtype=np.float64)
    team_acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])  # offPts, offPoss, defPts, defPoss
    on_acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    tot_pts = 0.0
    tot_poss = 0.0

    all_days = sorted(set(day_players.keys()) | set(by_day.keys()))
    first_day = True
    for day in all_days:
        # 1) STRICTLY CAUSAL SNAPSHOT BEFORE DAY `day` STINTS
        if day in day_players:
            if tot_poss > 0:
                rO, rD = solve_snapshot(XtX, Xty, LAM, P)
                rN = rO + rD
                lg_ortg = 100.0 * tot_pts / tot_poss
                o_net, oo_net, o_ortg, o_drtg, _ = compute_onoff_vec(all_pids, index, team_acc, on_acc, lg_ortg)
            else:
                rO = np.zeros(P); rD = np.zeros(P); rN = np.zeros(P)
                o_net = np.zeros(P); oo_net = np.zeros(P); o_ortg = np.zeros(P); o_drtg = np.zeros(P)

            if first_day:
                assert float(stint_poss.sum()) == 0.0 and float(np.abs(rN).max()) == 0.0, f"Leakage on first day {season} {day}!"
                first_day = False

            for gid_int, pid in day_players[day]:
                i = index[pid]
                rows_s.append(s_idx)
                rows_pid.append(pid)
                rows_gid.append(gid_int)
                rows_feats.append([
                    float(rO[i]), float(rD[i]), float(rN[i]),
                    float(o_net[i]), float(oo_net[i]), float(o_ortg[i]), float(o_drtg[i]),
                    float(stint_poss[i]),
                ])

        # 2) INGEST DAY `day` STINTS AFTER SNAPSHOT
        for _, op, dp, pts, poss, ot, dt in by_day.get(day, ()):
            y = 100.0 * pts / poss
            cols = [K] + [index[p] for p in op] + [P + index[p] for p in dp]
            sign = np.array([1.0] + [1.0] * len(op) + [-1.0] * len(dp), dtype=np.float64)
            XtX[np.ix_(cols, cols)] += poss * np.outer(sign, sign)
            Xty[cols] += poss * y * sign

            tot_pts += pts
            tot_poss += poss
            ta_o = team_acc[ot]; ta_o[0] += pts; ta_o[1] += poss
            ta_d = team_acc[dt]; ta_d[2] += pts; ta_d[3] += poss
            for p in op:
                stint_poss[index[p]] += poss
                oa = on_acc[(ot, p)]; oa[0] += pts; oa[1] += poss
            for p in dp:
                stint_poss[index[p]] += poss
                oa = on_acc[(dt, p)]; oa[2] += pts; oa[3] += poss

    # 3) END-OF-SEASON SNAPSHOT (for E-349 Team LOSO & live snapshot)
    rO, rD = solve_snapshot(XtX, Xty, LAM, P)
    rN = rO + rD
    lg_ortg = 100.0 * tot_pts / tot_poss
    o_net, oo_net, o_ortg, o_drtg, _ = compute_onoff_vec(all_pids, index, team_acc, on_acc, lg_ortg)

    eos = {}
    for i, pid in enumerate(all_pids):
        eos[pid] = {
            'rapm_O': float(rO[i]),
            'rapm_D': float(rD[i]),
            'rapm_net': float(rN[i]),
            'on_net_s': float(o_net[i]),
            'onoff_net_s': float(oo_net[i]),
            'on_ortg_rel_s': float(o_ortg[i]),
            'on_drtg_rel_s': float(o_drtg[i]),
            'stint_poss': float(stint_poss[i]),
        }

    print(f"  {season} (s={s_idx:2d}): days={len(all_days):3d}, P={P:3d}, rows={len(rows_gid):5d}, totPoss={tot_poss:.0f}, skipped={skipped}, time={time.time()-t0:.1f}s", flush=True)
    return rows_s, rows_pid, rows_gid, rows_feats, eos, names


def main():
    OUT_E348.mkdir(parents=True, exist_ok=True)
    OUT_E349.mkdir(parents=True, exist_ok=True)

    all_s, all_pid, all_gid, all_feats = [], [], [], []
    eos_by_season = {}
    names_by_season = {}

    for s_idx, season in enumerate(SEASONS_LIST):
        rs, rpid, rgid, rf, eos, names = process_season(s_idx, season)
        all_s.extend(rs)
        all_pid.extend(rpid)
        all_gid.extend(rgid)
        all_feats.extend(rf)
        if eos:
            eos_by_season[season] = eos
        names_by_season[season] = names

    feats_arr = np.array(all_feats, dtype=np.float32)
    out_npz = OUT_E348 / 'rolling_rapm_table.npz'
    np.savez_compressed(
        out_npz,
        s_idx=np.array(all_s, dtype=np.int32),
        pid=np.array(all_pid, dtype=np.int64),
        game_id=np.array(all_gid, dtype=np.int64),
        feats=feats_arr,  # [rapm_O, rapm_D, rapm_net, on_net_s, onoff_net_s, on_ortg_rel_s, on_drtg_rel_s, stint_poss]
        cols=np.array(['rapm_O', 'rapm_D', 'rapm_net', 'on_net_s', 'onoff_net_s', 'on_ortg_rel_s', 'on_drtg_rel_s', 'stint_poss']),
    )
    print(f"\nSaved {out_npz} ({feats_arr.shape})", flush=True)

    # Build z-scored season_stint_rapm.json for E-349 Team LOSO (plus live 2026-27)
    KEYS7 = ['rapm_O', 'rapm_D', 'rapm_net', 'on_net_s', 'onoff_net_s', 'on_ortg_rel_s', 'on_drtg_rel_s']
    season_rapm_z = {}
    for season, eos in eos_by_season.items():
        elig = [pid for pid, v in eos.items() if v['stint_poss'] >= 200.0]
        mu = {}
        sd = {}
        for k in KEYS7:
            vals = np.array([eos[p][k] for p in elig], dtype=np.float64)
            mu[k] = float(vals.mean())
            sd[k] = float(vals.std() + 1e-6)
        s_out = {}
        for pid in elig:
            v = eos[pid]
            vec = [float(np.clip((v[k] - mu[k]) / sd[k], -4.0, 4.0)) for k in KEYS7]
            s_out[str(pid)] = vec
        season_rapm_z[season] = s_out
    (OUT_E349 / 'season_stint_rapm.json').write_text(json.dumps(season_rapm_z), encoding='utf-8')
    print(f"Saved {OUT_E349 / 'season_stint_rapm.json'} seasons={list(season_rapm_z.keys())}", flush=True)

    # Save 2026-27 live snapshot (raw values for E-348 inference)
    latest26 = {str(pid): v for pid, v in eos_by_season['2026-27'].items()}
    (OUT_E348 / 'latest_2026_27.json').write_text(json.dumps(latest26, indent=1), encoding='utf-8')
    print(f"Saved {OUT_E348 / 'latest_2026_27.json'} ({len(latest26)} players)", flush=True)

    # Sanity Checks
    print("\n=== Sanity Check 1: 2025-26 End-of-Season Top 12 by rapm_net (stint_poss >= 1000) ===")
    eos25 = eos_by_season['2025-26']
    nm25 = names_by_season['2025-26']
    top25 = sorted([(v['rapm_net'], pid, v) for pid, v in eos25.items() if v['stint_poss'] >= 1000], key=lambda x: -x[0])
    for r, (net, pid, v) in enumerate(top25[:12], 1):
        print(f"  #{r:2d} {nm25.get(pid, pid):<24s} RAPM={net:+6.2f} (O={v['rapm_O']:+5.2f} D={v['rapm_D']:+5.2f}) OnOff={v['onoff_net_s']:+6.2f} poss={v['stint_poss']:.0f}")

    epm25_path = ROOT / 'data/external-impact/epm_self/epm_2025-26.csv'
    epm25 = {int(r['playerId']): float(r['O']) + float(r['D']) for r in csv.DictReader(open(epm25_path, encoding='utf-8-sig')) if float(r['stintPoss']) >= 1000}
    common = [p for p in epm25 if p in eos25 and eos25[p]['stint_poss'] >= 1000]
    rho25 = float(spearmanr([eos25[p]['rapm_net'] for p in common], [epm25[p] for p in common]).statistic)
    print(f"\n=== Sanity Check 2: 2025-26 rapm_net vs epm_2025-26 Spearman (N={len(common)}) = {rho25:.4f} ===")
    assert rho25 > 0.55, f"Sanity check failed: rho25={rho25:.4f} <= 0.55!"

    print("\n=== Sanity Check 3: 2026-27 (as of 2026-12-01) Key Players Stint RAPM & OnOff ===")
    eos26 = eos_by_season['2026-27']
    nm26 = names_by_season['2026-27']
    name_to_pid26 = {v: k for k, v in nm26.items()}
    for target in ['Stephen Curry', 'Victor Wembanyama', 'Nikola Jokić', 'Giannis Antetokounmpo',
                   'Shai Gilgeous-Alexander', 'Luka Dončić', 'Kawhi Leonard', 'Cooper Flagg', 'Zion Williamson',
                   'Jimmy Butler III', 'LeBron James', 'Kevin Durant']:
        pid = name_to_pid26.get(target)
        if pid and pid in eos26:
            v = eos26[pid]
            print(f"  {target:<24s} RAPM={v['rapm_net']:+6.2f} (O={v['rapm_O']:+5.2f} D={v['rapm_D']:+5.2f}) On={v['on_net_s']:+6.2f} OnOff={v['onoff_net_s']:+6.2f} poss={v['stint_poss']:.0f}")
        else:
            print(f"  {target:<24s} MISSING")


if __name__ == '__main__':
    main()
