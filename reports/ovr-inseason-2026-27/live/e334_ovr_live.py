"""E-334 線上滾動多任務球員 OVR 融合模組（13 季 L=40 豐富序列 + 多季衰減 EPM 先驗，15 模型集成）。
在 run_c4_live_rookie.py 合併老將與新秀、套完 mixBonus 與 formBonus 後呼叫：
  - 嚴格因果：只讀 GAME_DATE <= cutoff 的 2026-27 player-games / team-games
  - 讀 reports/E334-player-super-ens/e334_live_cache.npz + weights_prod/*.pt（CPU < 2 秒）
  - 計算 E-334 滾動分數（0.30*z(gmsc) + 0.70*z(epm)），對齊現役名單 OVR 均值與標準差後，
    依本季上場分鐘數平滑融合 w = 0.45 * min(1, (MIN26 + 150) / 450)（N=0 不動）。
  - 回退開關：E334_OVR=0 完全停用，還原舊 OVR。"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
E334_DIR = ROOT / 'reports/E334-player-super-ens'
E335_WEIGHTS = ROOT / 'reports/E335-player-structural-fix/weights_prod'
E344_WEIGHTS = ROOT / 'reports/E344-player-noage-liveepm/no_old_live_epm/weights_prod'
E347_DIR = ROOT / 'reports/E347-player-full-rebuild'
E347_WEIGHTS = E347_DIR / 'weights_prod'
E348_DIR = ROOT / 'reports/E348-player-rolling-rapm'
E348_WEIGHTS = E348_DIR / 'weights_prod'
STINTS_26 = ROOT / 'reports/defense-seventh/2026-27/stints/stints.jsonl'
CACHE_NPZ = E334_DIR / 'e334_live_cache.npz'
FAM_STATS_JSON = E334_DIR / 'e334_fam_stats.json'
WEIGHTS_DIR = E335_WEIGHTS if E335_WEIGHTS.is_dir() else (E334_DIR / 'weights_prod')
DOB_JSON = ROOT / 'data/defense-seventh/2026-27/birthdates.json'

ROOK_PRIOR = np.array([9.5, 13.0, 3.0, 1.3, 4.2, 1.0, 0.6, 2.0, 3.0, 1.2, 3.5, -1.5, -1.0, 0.54], dtype=np.float32)

_MEMO = {}
_STINT_CACHE = {}


def _model_mode() -> str:
    if os.environ.get('E348_RAPM62', '1') != '0' and (E348_WEIGHTS / 'norm_stats.npz').exists():
        return 'e348'
    if os.environ.get('E347_FULL52', '1') != '0' and (E347_WEIGHTS / 'norm_stats.npz').exists():
        return 'e347'
    if os.environ.get('E344_NO_OLD', '1') != '0' and (E344_WEIGHTS / 'norm_stats.npz').exists():
        return 'e344'
    return 'e335'


def _load_resources(mode: str | None = None):
    if mode is None:
        mode = _model_mode()
    if mode in _MEMO:
        return _MEMO[mode]
    if mode in ('e347', 'e348'):
        if str(E347_DIR) not in sys.path:
            sys.path.insert(0, str(E347_DIR))
        import train_ea as MDEF
        wdir = E348_WEIGHTS if mode == 'e348' else E347_WEIGHTS
        fams = ['DecayResNet', 'DecaySwiGLU', 'DecayTCNMix', 'DecayAttnNet']
        stat_dim = 62 if mode == 'e348' else 52
    else:
        if str(E334_DIR) not in sys.path:
            sys.path.insert(0, str(E334_DIR))
        import train_e334_prod as MDEF
        fams = ['DecayResNet', 'DecaySwiGLU', 'DecayTCNMix']
        stat_dim = 47

    c = np.load(CACHE_NPZ)
    pids = c['pids']
    pid_to_i = {int(p): i for i, p in enumerate(pids)}

    if mode in ('e347', 'e348'):
        fam_stats = json.loads((wdir / 'fam_stats.json').read_text(encoding='utf-8'))
        ns = np.load(wdir / 'norm_stats.npz')
        mu = ns['mu'].astype(np.float32)
        sd = ns['sd'].astype(np.float32)
        ridge = json.loads((wdir / 'ridge_live_epm_3head.json').read_text(encoding='utf-8'))
    elif mode == 'e344':
        wdir = E344_WEIGHTS
        fam_stats = json.loads((wdir / 'fam_stats.json').read_text(encoding='utf-8'))
        ns = np.load(wdir / 'norm_stats.npz')
        mu = ns['mu'].astype(np.float32)
        sd = ns['sd'].astype(np.float32)
        ridge = json.loads((wdir / 'ridge_live_epm.json').read_text(encoding='utf-8'))
    else:
        wdir = WEIGHTS_DIR
        fam_stats = json.loads(FAM_STATS_JSON.read_text(encoding='utf-8'))
        mu = c['mu'].astype(np.float32)
        sd = c['sd'].astype(np.float32)
        ridge = None

    dob = {}
    if DOB_JSON.exists():
        bd = json.loads(DOB_JSON.read_text(encoding='utf-8'))
        for pid, s in (bd.get('birthdates', bd) if isinstance(bd, dict) else {}).items():
            if isinstance(s, str) and len(s) >= 4:
                try:
                    dob[int(pid)] = int(s[:4])
                except ValueError:
                    pass

    models = {}
    for fam in fams:
        ms = []
        for s in range(5):
            m = MDEF.make_model(fam, 18, stat_dim, 40)
            m.load_state_dict(torch.load(wdir / f'{fam}_s{s}.pt', map_location='cpu'))
            m.eval()
            ms.append(m)
        models[fam] = ms

    entry = dict(
        mode=mode,
        mu=mu,
        sd=sd,
        ridge=ridge,
        pid_to_i=pid_to_i,
        prior_vec=c['prior_vec'],
        prior_meta=c['prior_meta'],
        epm_pf=c['epm_pf'],
        seq_vals=c['seq_vals'],
        seq_ords=c['seq_ords'],
        seq_len=c['seq_len'],
        fam_stats=fam_stats,
        models=models,
        dob=dob,
    )
    _MEMO[mode] = entry
    return entry


def _load_rs(path: Path):
    d = json.loads(path.read_text(encoding='utf-8'))
    d = d.get('data', d)
    rs = d['resultSets'][0] if isinstance(d['resultSets'], list) else d['resultSets']
    return [dict(zip(rs['headers'], r)) for r in rs['rowSet']]


def _parse_min(v):
    if v is None or v == '':
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if ':' in v:
        a, b = v.split(':')
        return int(a) + int(b) / 60.0
    return float(v)


def _gmsc(r):
    pts = float(r.get('PTS') or 0); fgm = float(r.get('FGM') or 0); fga = float(r.get('FGA') or 0)
    ftm = float(r.get('FTM') or 0); fta = float(r.get('FTA') or 0)
    orb = float(r.get('OREB') or 0); drb = float(r.get('DREB') or 0)
    stl = float(r.get('STL') or 0); ast = float(r.get('AST') or 0)
    blk = float(r.get('BLK') or 0); pf = float(r.get('PF') or 0); tov = float(r.get('TOV') or 0)
    return pts + 0.4 * fgm - 0.7 * fga - 0.4 * (fta - ftm) + 0.7 * orb + 0.3 * drb + stl + 0.7 * ast + 0.7 * blk - 0.4 * pf - tov


def _load_causal_tswap(out_dir: Path | None, cutoff: str | None) -> dict[int, float]:
    """嚴格因果載入 t-swap.json（優先 out_dir，否則取 <= cutoff 最新日期），回傳 {pid: ownPts100 - oppPts100}。"""
    cand: Path | None = None
    if out_dir is not None and (out_dir / 't-swap.json').exists():
        cand = out_dir / 't-swap.json'
    else:
        live_root = ROOT / 'reports/ovr-inseason-2026-27/live'
        if live_root.is_dir():
            days = sorted(
                d.name for d in live_root.iterdir()
                if d.is_dir() and len(d.name) == 10 and d.name[4] == '-'
                and (cutoff is None or d.name <= cutoff) and (d / 't-swap.json').exists()
            )
            if days:
                cand = live_root / days[-1] / 't-swap.json'
    if cand is None:
        return {}
    try:
        ts = json.loads(cand.read_text(encoding='utf-8'))
        own = ts.get('ownPts100') or {}; opp = ts.get('oppPts100') or {}
        return {int(p): float(own[p]) - float(opp[p]) for p in own if p in opp}
    except Exception:
        return {}


def _compute_live_stint_rapm(gid_to_date: dict[int, str], cutoff: str | None) -> dict[int, dict[str, float]]:
    """Strictly causal within-season Stint RAPM (lam=3000) + shrunk On/Off (k=300) for <= cutoff."""
    if not STINTS_26.exists():
        return {}
    cache_key = (cutoff or '', STINTS_26.stat().st_mtime_ns, len(gid_to_date))
    if cache_key in _STINT_CACHE:
        return _STINT_CACHE[cache_key]

    obs = []
    pids_set: set[int] = set()
    with open(STINTS_26, encoding='utf-8') as f:
        for line in f:
            s = json.loads(line)
            if s.get('seconds', 0) <= 0 or len(s.get('teams', [])) != 2:
                continue
            gid_int = int(str(s['id']).lstrip('0') or '0')
            gdate = gid_to_date.get(gid_int)
            if gdate is None or (cutoff is not None and gdate > cutoff):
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
                obs.append((op, dp, pts, poss, ot, dt))
                pids_set.update(op)
                pids_set.update(dp)

    if not obs or not pids_set:
        _STINT_CACHE[cache_key] = {}
        return {}

    pids = sorted(pids_set)
    P = len(pids)
    K = 2 * P
    index = {pid: i for i, pid in enumerate(pids)}
    XtX = np.zeros((K + 1, K + 1), dtype=np.float64)
    Xty = np.zeros(K + 1, dtype=np.float64)
    stint_poss = np.zeros(P, dtype=np.float64)
    team_acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    on_acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    tot_pts = 0.0
    tot_poss = 0.0

    for op, dp, pts, poss, ot, dt in obs:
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

    if tot_poss <= 0.0:
        _STINT_CACHE[cache_key] = {}
        return {}

    idx_k = np.arange(K)
    XtX[idx_k, idx_k] += 3000.0
    b = np.linalg.solve(XtX, Xty)
    rO = b[:P]
    rD = b[P:K]
    rN = rO + rD

    lg_ortg = 100.0 * tot_pts / tot_poss
    agg = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0])
    for (tid, pid), o in on_acc.items():
        on_op, on_opp, on_dp, on_dpp = o
        on_tot = on_opp + on_dpp
        if on_tot <= 0 or on_opp <= 0 or on_dpp <= 0:
            continue
        t = team_acc[tid]
        off_op = t[0] - on_op; off_opp = t[1] - on_opp
        off_dp = t[2] - on_dp; off_dpp = t[3] - on_dpp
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
        a[4] += on_tot * (lg_ortg - on_drtg)

    out: dict[int, dict[str, float]] = {}
    for i, pid in enumerate(pids):
        a = agg.get(pid)
        if a is not None and a[0] > 0:
            tot = a[0]
            w = tot / (tot + 300.0)
            on_n = w * (a[1] / tot)
            oo_n = w * (a[2] / tot)
            o_o = w * (a[3] / tot)
            o_d = w * (a[4] / tot)
        else:
            on_n = oo_n = o_o = o_d = 0.0
        out[pid] = {
            'rapm_O': float(rO[i]),
            'rapm_D': float(rD[i]),
            'rapm_net': float(rN[i]),
            'on_net_s': float(on_n),
            'onoff_net_s': float(oo_n),
            'on_ortg_rel_s': float(o_o),
            'on_drtg_rel_s': float(o_d),
            'stint_poss': float(stint_poss[i]),
        }
    _STINT_CACHE[cache_key] = out
    return out


def apply(merged: list[dict], r1, data26_dir: Path, cutoff: str | None = None, out_dir: Path | None = None) -> dict | None:
    """原地更新 merged 中每位 N>0 球員的 _ovr / ovr / dOVR / e334Bonus。回傳明細 dict 供記錄。"""
    if os.environ.get('E334_OVR', '1') == '0':
        return None
    mode = _model_mode()
    if not (CACHE_NPZ.exists() and (mode in ('e348', 'e347', 'e344') or (FAM_STATS_JSON.exists() and WEIGHTS_DIR.is_dir()))):
        return None

    res = _load_resources(mode)
    torch.set_num_threads(min(4, os.cpu_count() or 2))

    # 讀本季 2026-27 比賽（嚴格 <= cutoff）
    trows = _load_rs(data26_dir / 'team-games.json')
    prows = _load_rs(data26_dir / 'player-games.json')

    t_parsed, g_teams, g_margin = [], defaultdict(list), {}
    max_d_ord = 0
    for r in trows:
        dstr = str(r['GAME_DATE'])[:10]
        if cutoff and dstr > cutoff:
            continue
        try:
            d_ord = dt.date.fromisoformat(dstr).toordinal()
        except ValueError:
            continue
        if d_ord > max_d_ord:
            max_d_ord = d_ord
        gid = str(r['GAME_ID']); tid = int(r['TEAM_ID']); tm = float(r.get('PLUS_MINUS') or 0)
        g_margin[(gid, tid)] = tm
        g_teams[gid].append(tid)
        t_parsed.append((d_ord, gid, tid, tm))

    t_parsed.sort(key=lambda x: (x[0], x[1]))
    t_sum, t_cnt, pre_net = defaultdict(float), defaultdict(int), {}
    by_day = defaultdict(list)
    for x in t_parsed:
        by_day[x[0]].append(x)
    for day in sorted(by_day):
        for d_ord, gid, tid, tm in by_day[day]:
            pre_net[(gid, tid)] = t_sum[tid] / (t_cnt[tid] + 8.0)
        for d_ord, gid, tid, tm in by_day[day]:
            t_sum[tid] += tm; t_cnt[tid] += 1
    opp_of = {}
    for gid, tids in g_teams.items():
        if len(tids) == 2:
            opp_of[(gid, tids[0])] = tids[1]; opp_of[(gid, tids[1])] = tids[0]

    by_pid = defaultdict(list)
    gid_to_date: dict[int, str] = {}
    for r in prows:
        dstr = str(r['GAME_DATE'])[:10]
        if cutoff and dstr > cutoff:
            continue
        gid_int = int(str(r['GAME_ID']).lstrip('0') or '0')
        gid_to_date[gid_int] = dstr
        mn = _parse_min(r.get('MIN'))
        if mn <= 0:
            continue
        try:
            d_ord = dt.date.fromisoformat(dstr).toordinal()
        except ValueError:
            continue
        pid = int(r['PLAYER_ID']); gid = str(r['GAME_ID']); tid = int(r['TEAM_ID'])
        gs = _gmsc(r)
        pts = float(r.get('PTS') or 0); ast = float(r.get('AST') or 0)
        orb = float(r.get('OREB') or 0); drb = float(r.get('DREB') or 0)
        stl = float(r.get('STL') or 0); blk = float(r.get('BLK') or 0)
        tov = float(r.get('TOV') or 0); pf_ = float(r.get('PF') or 0)
        fga = float(r.get('FGA') or 0); fta = float(r.get('FTA') or 0)
        fg3m = float(r.get('FG3M') or 0); fg3a = float(r.get('FG3A') or 0)
        pm = float(r.get('PLUS_MINUS') or 0)
        tm = g_margin.get((gid, tid), 0.0)
        on_off = pm - tm * (mn / 48.0)
        opp_tid = opp_of.get((gid, tid))
        opp_net = pre_net.get((gid, opp_tid), 0.0) if opp_tid is not None else 0.0
        by_pid[pid].append((d_ord, gid, mn, gs, pts, ast, orb, drb, stl, blk, tov, pf_, fga, fta, fg3m, fg3a, pm, on_off, opp_net))

    ref_ord = (dt.date.fromisoformat(cutoff).toordinal() + 1) if cutoff else (max_d_ord + 1)

    pid_to_i = res['pid_to_i']
    # Fix 1 (E-335): 包含 N>0 現役球員＋有歷史底盤的 N=0 傷缺/復出老將（避免如 KPJ 卡在虛高舊卡）
    active_rows = [r for r in merged if int(r.get('N') or 0) > 0 or int(r['playerId']) in pid_to_i]
    if not active_rows:
        return None

    dob = res['dob']
    N_act = len(active_rows)
    stat_mat = np.zeros((N_act, 47), dtype=np.float32)
    seq_mat = np.zeros((N_act, 40, 18), dtype=np.float32)
    cmins = np.zeros(N_act, dtype=np.float32)
    ages = np.zeros(N_act, dtype=np.float32)

    for idx_r, r in enumerate(active_rows):
        pid = int(r['playerId'])
        ci = pid_to_i.get(pid)
        if ci is not None:
            prior_vec = res['prior_vec'][ci]
            prior_mpg, has_p, pw = res['prior_meta'][ci]
            epm_pf = res['epm_pf'][ci]
            h_len = int(res['seq_len'][ci])
            cseq = [(int(res['seq_ords'][ci, k]), res['seq_vals'][ci, k]) for k in range(h_len)]
        else:
            prior_vec = ROOK_PRIOR
            prior_mpg, has_p, pw = 18.0, 0.0, 0.0
            epm_pf = np.zeros(10, dtype=np.float32)
            cseq = []

        pseq = sorted(by_pid.get(pid, []), key=lambda x: (x[0], x[1]))
        c_min = 0.0; c_acc = np.zeros(15, np.float64)
        for row in pseq:
            (d_ord, gid, mn, gs, pts, ast, orb, drb, stl, blk, tov, pf_, fga, fta, fg3m, fg3a, pm, on_off, opp_net) = row
            c_min += mn
            c_acc += np.array([gs, pts, ast, orb, drb, stl, blk, tov, pf_, fg3m, fg3a, pm, on_off, fga, fta], np.float64)
            dts_g = 2.0 * (fga + 0.44 * fta)
            ts_g = (pts / dts_g) if dts_g > 0 else 0.55
            gv = np.array([
                mn / 36.0, gs / 15.0, pts / 20.0, ast / 6.0, orb / 3.0, drb / 7.0,
                stl / 2.0, blk / 2.0, tov / 3.0, pf_ / 4.0, fg3m / 3.0, fg3a / 7.0,
                ts_g - 0.55, pm / 15.0, on_off / 12.0, opp_net / 10.0,
            ], dtype=np.float32)
            cseq.append((d_ord, gv))

        if c_min > 0:
            f36 = 36.0 / c_min
            c_dts = 2.0 * (c_acc[13] + 0.44 * c_acc[14])
            c_ts = (c_acc[1] / c_dts) if c_dts > 0 else 0.55
            cur_v = np.concatenate([c_acc[:13] * f36, [c_ts]]).astype(np.float32)
            cur_mpg = c_min / max(1, len(pseq))
        else:
            cur_v = prior_vec.copy(); cur_mpg = prior_mpg

        age = float(2026 - dob[pid]) if pid in dob else 25.0
        cmins[idx_r] = c_min
        ages[idx_r] = age
        a_raw = (age - 25.5) / 4.0
        a_soft = min(a_raw, 2.125) + 0.35 * max(0.0, a_raw - 2.125)
        stat_37 = np.concatenate([
            prior_vec, cur_v,
            [prior_mpg / 36.0, cur_mpg / 36.0, has_p, pw / 10.0,
             math.log1p(c_min) / 8.0, float(len(pseq)) / 82.0,
             a_soft, min(a_soft * a_soft, 4.5), 0.0],
        ]).astype(np.float32)
        stat_mat[idx_r, :37] = stat_37
        stat_mat[idx_r, 37:] = epm_pf

        recent = cseq[-40:]
        off = 40 - len(recent)
        for k, (pd_ord, gv) in enumerate(recent):
            dt_days = min(180.0, max(1.0, float(ref_ord - pd_ord)))
            seq_mat[idx_r, off + k, :16] = gv
            seq_mat[idx_r, off + k, 16] = math.log1p(dt_days) / 5.0
            seq_mat[idx_r, off + k, 17] = 1.0

    if mode in ('e347', 'e348') and res.get('ridge') is not None:
        rd = res['ridge']
        young_z = np.maximum(0.0, 26.0 - ages) / 4.0
        has_any = (stat_mat[:, 46] > 0.5)
        pO = np.where(has_any, stat_mat[:, 37] * 5.0, -0.5).astype(np.float32)
        pD = np.where(has_any, stat_mat[:, 38] * 5.0, -0.5).astype(np.float32)
        pN = np.where(has_any, stat_mat[:, 39] * 5.0, -1.0).astype(np.float32)
        log_w = stat_mat[:, 40]
        trend = stat_mat[:, 43] * 5.0
        mx_n = np.where(has_any, stat_mat[:, 44] * 5.0, -1.0).astype(np.float32)

        x_box = np.concatenate([stat_mat[:, 14:28], stat_mat[:, 29:30]], axis=1).astype(np.float64)
        x_std = np.clip((x_box - np.array(rd['x_mu'])) / np.array(rd['x_sd']), -6.0, 6.0)
        hats = {}
        for key, p_arr in [('O', pO), ('D', pD), ('net', pN)]:
            h_info = rd['heads'][key]
            ch = (x_std @ np.array(h_info['coef']) + h_info['intercept']).astype(np.float32)
            hats[key] = np.where(cmins > 0.0, ch, p_arr)

        w_cur = (cmins / (cmins + float(rd.get('k_cur', 350.0)))).astype(np.float32)
        fade = 1.0 - w_cur
        bO = w_cur * hats['O'] + fade * pO
        bD = w_cur * hats['D'] + fade * pD
        bN = w_cur * hats['net'] + fade * pN

        n_cols = 62 if mode == 'e348' else 52
        stat_use = np.zeros((N_act, n_cols), dtype=np.float32)
        stat_use[:, :34] = stat_mat[:, :34]
        stat_use[:, 34] = young_z
        stat_use[:, 35] = stat_mat[:, 36]
        stat_use[:, 36] = (pO * fade) / 5.0
        stat_use[:, 37] = (pD * fade) / 5.0
        stat_use[:, 38] = (pN * fade) / 5.0
        stat_use[:, 39] = np.clip(hats['O'], -8.0, 10.0) / 5.0
        stat_use[:, 40] = np.clip(hats['D'], -8.0, 10.0) / 5.0
        stat_use[:, 41] = np.clip(hats['net'], -10.0, 12.0) / 5.0
        stat_use[:, 42] = np.clip(bO, -8.0, 10.0) / 5.0
        stat_use[:, 43] = np.clip(bD, -8.0, 10.0) / 5.0
        stat_use[:, 44] = np.clip(bN, -10.0, 12.0) / 5.0
        stat_use[:, 45] = np.clip(w_cur * (hats['O'] - pO), -6.0, 6.0) / 5.0
        stat_use[:, 46] = np.clip(w_cur * (hats['D'] - pD), -6.0, 6.0) / 5.0
        stat_use[:, 47] = np.clip(w_cur * (hats['net'] - pN), -8.0, 8.0) / 5.0
        stat_use[:, 48] = log_w
        stat_use[:, 49] = (trend * fade) / 5.0
        stat_use[:, 50] = (mx_n * fade) / 5.0
        stat_use[:, 51] = w_cur

        if mode == 'e348':
            live_rapm = _compute_live_stint_rapm(gid_to_date, cutoff)
            for i_row, r_act in enumerate(active_rows):
                rec = live_rapm.get(int(r_act['playerId']))
                if rec is None:
                    continue
                s_poss = float(rec['stint_poss'])
                has_s = 1.0 if s_poss >= 30.0 else 0.0
                stat_use[i_row, 52] = has_s * np.clip(rec['rapm_O'], -8.0, 10.0) / 5.0
                stat_use[i_row, 53] = has_s * np.clip(rec['rapm_D'], -8.0, 10.0) / 5.0
                stat_use[i_row, 54] = has_s * np.clip(rec['rapm_net'], -10.0, 12.0) / 5.0
                stat_use[i_row, 55] = has_s * np.clip(rec['on_net_s'], -25.0, 25.0) / 10.0
                stat_use[i_row, 56] = has_s * np.clip(rec['onoff_net_s'], -25.0, 25.0) / 10.0
                stat_use[i_row, 57] = has_s * np.clip(rec['on_ortg_rel_s'], -20.0, 20.0) / 10.0
                stat_use[i_row, 58] = has_s * np.clip(rec['on_drtg_rel_s'], -20.0, 20.0) / 10.0
                stat_use[i_row, 59] = has_s * np.clip(rec['rapm_net'] - hats['net'][i_row], -10.0, 10.0) / 5.0
                stat_use[i_row, 60] = math.log1p(max(0.0, s_poss)) / 9.0
                stat_use[i_row, 61] = has_s
    elif mode == 'e344' and res.get('ridge') is not None:
        rd = res['ridge']
        young_z = np.maximum(0.0, 26.0 - ages) / 4.0
        x_box = np.concatenate([stat_mat[:, 14:28], stat_mat[:, 29:30]], axis=1).astype(np.float64)
        x_std = np.clip((x_box - np.array(rd['x_mu'])) / np.array(rd['x_sd']), -6.0, 6.0)
        cur_hat = (x_std @ np.array(rd['coef']) + rd['intercept']).astype(np.float32)
        has_any = (stat_mat[:, 46] > 0.5)
        mn_raw = np.where(has_any, stat_mat[:, 39] * 5.0, -1.0).astype(np.float32)
        cur_hat = np.where(cmins > 0.0, cur_hat, mn_raw)
        w_cur = (cmins / (cmins + 400.0)).astype(np.float32)
        blended = w_cur * cur_hat + (1.0 - w_cur) * mn_raw
        stat_mat[:, 34] = young_z.astype(np.float32)
        stat_mat[:, 35] = np.clip(w_cur * (cur_hat - mn_raw), -8.0, 8.0) / 5.0
        stat_mat[:, 45] = np.clip(blended, -10.0, 12.0) / 5.0
        stat_use = stat_mat
    else:
        stat_use = stat_mat

    stat_n = np.clip((stat_use - res['mu'][None, :]) / res['sd'][None, :], -6.0, 6.0)
    sq_t = torch.from_numpy(seq_mat)
    st_t = torch.from_numpy(stat_n)

    fam_g, fam_e = [], []
    with torch.no_grad():
        for fam, ms in res['models'].items():
            outs = np.mean([m(sq_t, st_t).numpy() for m in ms], axis=0)
            fs = res['fam_stats'][fam]
            fam_g.append((outs[:, 0] - fs['g_mu']) / fs['g_sd'])
            fam_e.append((outs[:, 1] - fs['e_mu']) / fs['e_sd'])

    z_g = np.mean(fam_g, axis=0)
    z_e = np.mean(fam_e, axis=0)
    # Fix 2 (E-335/E-336 DEC_40 we40): 0.60*GmSc + 0.40*EPM（盲測 4 關全過：EPM*W 0.7514 / GameBrier 0.20141 / 2K27 0.8129；回退 E334_WE=0.60）
    w_epm = float(os.environ.get('E334_WE', '0.40'))
    z_e334 = (1.0 - w_epm) * z_g + w_epm * z_e

    # Scale-match z_e334 and causal T-swap net to current active pool OVR distribution
    cur_ovrs = np.array([float(r['_ovr']) for r in active_rows], dtype=np.float64)
    ovr_mu = float(cur_ovrs.mean())
    ovr_sd = float(cur_ovrs.std() + 1e-6)
    e_mu = float(z_e334.mean())
    e_sd = float(z_e334.std() + 1e-6)
    e334_ovr = ovr_mu + (z_e334 - e_mu) / e_sd * ovr_sd

    use_dec25 = (os.environ.get('E336_DEC25', '1') != '0')
    cap_n0 = (os.environ.get('E336_N0_CAP', '1') != '0')
    t_net = _load_causal_tswap(out_dir, cutoff) if use_dec25 else {}
    t_ovrs: dict[int, float] = {}
    if t_net:
        t_vals = [t_net[int(r['playerId'])] for r in active_rows if int(r['playerId']) in t_net]
        if len(t_vals) >= 30 and np.std(t_vals) > 1e-6:
            t_mu = float(np.mean(t_vals)); t_sd = float(np.std(t_vals) + 1e-6)
            t_ovrs = {p: ovr_mu + (v - t_mu) / t_sd * ovr_sd for p, v in t_net.items()}

    w_max = float(os.environ.get('E334_W', '0.45'))
    details = {}
    for idx_r, r in enumerate(active_rows):
        old_o = float(r['_ovr'])
        pid = int(r['playerId'])
        gp_r = int(r.get('N') or 0)
        mn26 = float(r.get('MIN26') or 0.0)
        has_hist = pid in pid_to_i
        e_val = float(e334_ovr[idx_r])
        t_val = t_ovrs.get(pid)
        if use_dec25 and t_val is not None:
            # E-336 DEC_40 we40（40% 舊卡 + 15% T + 45% E-335；2025-26 盲測四關全過 + 解決老將先驗與後衛低估）
            if has_hist:
                w_c, w_t, w_s = (0.40, 0.15, 0.45) if gp_r > 0 else (0.45, 0.15, 0.40)
            else:
                w_s = 0.45 * min(1.0, (mn26 + 100.0) / 450.0)
                w_t = 0.15 * min(1.0, mn26 / 300.0)
                w_c = 1.0 - w_s - w_t
            new_o = max(40.0, w_c * old_o + w_t * t_val + w_s * e_val)
            w = w_s + w_t
        else:
            if has_hist:
                w = w_max if gp_r > 0 else (w_max * 0.78)
            else:
                w = w_max * min(1.0, (mn26 + 100.0) / 450.0)
            new_o = max(40.0, (1.0 - w) * old_o + w * e_val)
        # N=0 傷缺老將僅用於下修虛高舊卡（如 KPJ），本季一場未打不應被反向上調
        if cap_n0 and gp_r == 0 and new_o > old_o:
            new_o = old_o
        r['_ovr'] = new_o
        r['ovr'] = r1(new_o)
        if r.get('lastOVR') not in (None, ''):
            r['dOVR'] = round(new_o - float(r['lastOVR']), 2)
        bonus = round(new_o - old_o, 2)
        r['e334Bonus'] = bonus
        details[str(r['playerId'])] = {'old': round(old_o, 2), 'e334': round(e_val, 2), 't': round(t_val, 2) if t_val is not None else None, 'w': round(w, 3), 'bonus': bonus}

    for r in merged:
        if 'e334Bonus' not in r:
            r['e334Bonus'] = 0.0
    return details
