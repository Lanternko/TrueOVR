"""E-344 四關盲測稽核＋2026-12-01 實戰預覽：
比較 BASE_E335（現行）、ARM1_NO_AGE（純去年齡懲罰）、ARM2_NO_AGE_LIVE_EPM（去年齡＋即時 EPM 代理）。
完全唯讀、不改動線上檔案。"""
import csv, importlib.util, json, math, sys
from collections import defaultdict
import datetime as dt
from pathlib import Path
import numpy as np
import torch
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
E344_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'reports/ovr-inseason-2026-27/live'))
sys.path.insert(0, str(ROOT / 'reports/E334-player-super-ens'))

_sp = importlib.util.spec_from_file_location('e269_eval', ROOT / 'reports/E269-def-coef-pooling/e269_eval.py')
X269 = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(X269)
P269 = X269.P

import e334_ovr_live as el
import train_e344 as T344


def z_map(d):
    vals = np.array(list(d.values()), float)
    return {k: (v - float(vals.mean())) / float(vals.std() + 1e-6) for k, v in d.items()}


def load_t_net(season):
    sw = json.load(open(ROOT / f'reports/E314-multiseason-decomposed/work/swap-D_add-{season}.json', encoding='utf-8'))
    return {int(p): float(sw['ownPts100'][p]) - float(sw['oppPts100'][p]) for p in sw['ownPts100']}


def four_gate_table():
    cur24 = json.load(open(ROOT / 'reports/E287-offdef-align-t/cur-2024-25.json', encoding='utf-8'))
    t24 = z_map(load_t_net('2024-25'))
    c24 = z_map({int(p): float(v['ovr']) for p, v in cur24.items()})
    _, mp25 = P269.pop_of('2025-26')
    epm25 = {int(r['playerId']): (float(r['O']) + float(r['D'])) * P269.wfun(mp25[int(r['playerId'])])
             for r in csv.DictReader(open(ROOT / 'data/external-impact/epm_self/epm_2025-26.csv', encoding='utf-8-sig'))
             if float(r['stintPoss']) >= 1000 and int(r['playerId']) in mp25}
    pids24 = [int(p) for p in cur24 if int(p) in epm25]
    y25 = np.array([epm25[p] for p in pids24])

    card25 = list(csv.DictReader(open(ROOT / 'reports/card-0.3.0/ranking.csv', encoding='utf-8-sig')))
    k2_rows = list(csv.DictReader(open(ROOT / 'reports/ovr-v55-2k27-compare/2k27_ratings.csv', encoding='utf-8')))
    k2_ovr = {P269.norm(r['name']): float(r['overall2k']) for r in k2_rows if r.get('overall2k')}
    cur25 = json.load(open(ROOT / 'reports/E287-offdef-align-t/cur-2025-26.json', encoding='utf-8'))
    nm2pid = {P269.norm(v['name']): int(p) for p, v in cur25.items()}
    t25 = z_map(load_t_net('2025-26'))
    c25 = z_map({nm2pid[P269.norm(r['name'])]: float(r['ovr']) for r in card25 if P269.norm(r['name']) in nm2pid})
    helps = [float(r['help']) for r in card25 if float(r.get('MIN') or 0) >= 500 and r.get('help')]
    help_p75 = float(np.percentile(helps, 75))

    sources = [
        ('BASE_E335 (soft age)', ROOT / 'reports/E332-player-multiepm-decay/work/e332_test_preds.npz'),
        ('ARM1_NO_AGE', E344_DIR / 'no_age/blind25/blind25_preds.npz'),
        ('ARM2_NO_AGE_LIVE_EPM', E344_DIR / 'no_age_live_epm/blind25/blind25_preds.npz'),
        ('ARM3_NO_OLD_LIVE_EPM', E344_DIR / 'no_old_live_epm/blind25/blind25_preds.npz'),
    ]

    print('=== Table 1: 2025-26 Strict Blind 4-Gate Audit ===')
    print(f"{'Variant':<42} | {'EPM*W':>6} {'Brier':>7} {'NextRho':>7} {'2K27':>6} {'Rim30':>5}")
    for sname, npz_p in sources:
        d = np.load(npz_p)
        va_meta, va_g, va_e = d['va_meta'], d['va_g'], d['va_e']
        te_meta, te_g, te_e, y1_te = d['meta_te'], d['te_g'], d['te_e'], d['y1_te']
        m25 = (te_meta[:, 0] == 11)
        mt25, y1_25 = te_meta[m25], y1_te[m25]

        for mode, wc, wt, ws, we in [
            ('RAW_wE60', 0.00, 0.00, 1.00, 0.60),
            ('RAW_wE40', 0.00, 0.00, 1.00, 0.40),
            ('DEC40_wE40', 0.40, 0.15, 0.45, 0.40),
        ]:
            va_m = (1 - we) * va_g + we * va_e
            te_m = (1 - we) * te_g + we * te_e
            s24 = {int(va_meta[i, 1]): float(va_m[i]) for i in range(len(va_meta))}
            s25 = {int(te_meta[i, 1]): float(te_m[i]) for i in range(len(te_meta)) if int(te_meta[i, 0]) == 11}
            x_oos = np.array([wc * c24.get(p, -0.5) + wt * t24.get(p, c24.get(p, -0.5)) + ws * s24.get(p, c24.get(p, -0.5)) for p in pids24])
            r_oos = float(spearmanr(x_oos, y25)[0])

            scored = []
            for r in card25:
                nm = P269.norm(r['name']); pid = nm2pid.get(nm)
                if pid is None:
                    continue
                sc = wc * c25.get(pid, -0.5) + wt * t25.get(pid, c25.get(pid, -0.5)) + ws * s25.get(pid, c25.get(pid, -0.5))
                scored.append((sc, nm, float(r.get('MIN') or 0), (r['pos'] in ('C', 'PF')) and (float(r.get('help') or 0) >= help_p75)))
            scored.sort(key=lambda x: -x[0])
            rim30 = sum(1 for x in scored[:30] if x[3])
            xk = [x[0] for x in scored if x[2] >= 500 and x[1] in k2_ovr]
            yk = [k2_ovr[x[1]] for x in scored if x[2] >= 500 and x[1] in k2_ovr]
            r_2k = float(spearmanr(xk, yk)[0])

            pred = np.array([wc * c24.get(int(mt25[i, 1]), -0.5) + wt * t24.get(int(mt25[i, 1]), c24.get(int(mt25[i, 1]), -0.5)) + ws * te_m[m25][i] for i in range(len(mt25))])
            r1 = float(spearmanr(pred, y1_25).statistic)
            by_g = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, -1])
            for i in range(len(pred)):
                gid, ih, mn, w = int(mt25[i, 2]), int(mt25[i, 4]), float(mt25[i, 5]), int(mt25[i, 6])
                g = by_g[gid]
                if ih == 1:
                    g[0] += pred[i] * mn; g[1] += mn; g[4] = w
                else:
                    g[2] += pred[i] * mn; g[3] += mn
            diffs, ys = [], []
            for g in by_g.values():
                if g[1] >= 180 and g[3] >= 180 and g[4] in (0, 1):
                    diffs.append(g[0] / g[1] - g[2] / g[3]); ys.append(g[4])
            diffs, ys = np.array(diffs), np.array(ys)
            probs = np.zeros(len(diffs))
            for f in range(5):
                te_f = (np.arange(len(diffs)) % 5 == f); tr_f = ~te_f
                a, b = 0.0, 0.25
                for _ in range(15):
                    p = 1.0 / (1.0 + np.exp(-np.clip(a + b * diffs[tr_f], -20, 20))); w_ = p * (1 - p) + 1e-6
                    g0 = (p - ys[tr_f]).sum(); g1 = ((p - ys[tr_f]) * diffs[tr_f]).sum()
                    h00 = w_.sum(); h01 = (w_ * diffs[tr_f]).sum(); h11 = (w_ * diffs[tr_f] * diffs[tr_f]).sum() + 1e-4
                    det = h00 * h11 - h01 * h01
                    a -= (h11 * g0 - h01 * g1) / det; b -= (-h01 * g0 + h00 * g1) / det
                probs[te_f] = 1.0 / (1.0 + np.exp(-np.clip(a + b * diffs[te_f], -20, 20)))
            brier = float(np.mean((probs - ys) ** 2))
            print(f"{sname + ' | ' + mode:<42} | {r_oos:.4f} {brier:.5f} {r1:7.4f} {r_2k:.4f} {rim30:5d}")


def build_live_2026_12_01_inputs():
    res = el._load_resources()
    ldir = ROOT / 'reports/ovr-inseason-2026-27/live/2026-12-01'
    rows = list(csv.DictReader(open(ldir / 'ranking.csv', encoding='utf-8')))
    ts = json.loads((ldir / 't-swap.json').read_text(encoding='utf-8'))
    t_net = {int(p): float(ts['ownPts100'][p]) - float(ts['oppPts100'][p]) for p in ts['ownPts100'] if p in ts['oppPts100']}

    data26 = ROOT / 'data/season-source-2026-27'
    cutoff = '2026-12-01'
    trows = el._load_rs(data26 / 'team-games.json')
    prows = el._load_rs(data26 / 'player-games.json')
    t_parsed, g_teams, g_margin = [], defaultdict(list), {}
    for r in trows:
        dstr = str(r['GAME_DATE'])[:10]
        if dstr > cutoff: continue
        d_ord = dt.date.fromisoformat(dstr).toordinal()
        gid, tid, tm = str(r['GAME_ID']), int(r['TEAM_ID']), float(r.get('PLUS_MINUS') or 0)
        g_margin[(gid, tid)] = tm; g_teams[gid].append(tid); t_parsed.append((d_ord, gid, tid, tm))
    t_parsed.sort()
    t_sum, t_cnt, pre_net = defaultdict(float), defaultdict(int), {}
    by_day = defaultdict(list)
    for x in t_parsed: by_day[x[0]].append(x)
    for day in sorted(by_day):
        for d_ord, gid, tid, tm in by_day[day]: pre_net[(gid, tid)] = t_sum[tid] / (t_cnt[tid] + 8.0)
        for d_ord, gid, tid, tm in by_day[day]: t_sum[tid] += tm; t_cnt[tid] += 1
    opp_of = {}
    for gid, tids in g_teams.items():
        if len(tids) == 2: opp_of[(gid, tids[0])] = tids[1]; opp_of[(gid, tids[1])] = tids[0]

    by_pid = defaultdict(list)
    for r in prows:
        dstr = str(r['GAME_DATE'])[:10]
        if dstr > cutoff: continue
        mn = el._parse_min(r.get('MIN'))
        if mn <= 0: continue
        d_ord = dt.date.fromisoformat(dstr).toordinal()
        pid, gid, tid = int(r['PLAYER_ID']), str(r['GAME_ID']), int(r['TEAM_ID'])
        gs = el._gmsc(r)
        pts = float(r.get('PTS') or 0); ast = float(r.get('AST') or 0); orb = float(r.get('OREB') or 0); drb = float(r.get('DREB') or 0)
        stl = float(r.get('STL') or 0); blk = float(r.get('BLK') or 0); tov = float(r.get('TOV') or 0); pf_ = float(r.get('PF') or 0)
        fga = float(r.get('FGA') or 0); fta = float(r.get('FTA') or 0); fg3m = float(r.get('FG3M') or 0); fg3a = float(r.get('FG3A') or 0)
        pm = float(r.get('PLUS_MINUS') or 0); tm = g_margin.get((gid, tid), 0.0); on_off = pm - tm * (mn / 48.0)
        opp_tid = opp_of.get((gid, tid)); opp_net = pre_net.get((gid, opp_tid), 0.0) if opp_tid is not None else 0.0
        by_pid[pid].append((d_ord, gid, mn, gs, pts, ast, orb, drb, stl, blk, tov, pf_, fga, fta, fg3m, fg3a, pm, on_off, opp_net))

    ref_ord = dt.date.fromisoformat(cutoff).toordinal() + 1
    pid_to_i = res['pid_to_i']; dob = res['dob']
    active = [r for r in rows if int(r.get('N') or 0) > 0 or int(r['playerId']) in pid_to_i]
    N_act = len(active)
    stat_mat = np.zeros((N_act, 47), dtype=np.float32)
    seq_mat = np.zeros((N_act, 40, 18), dtype=np.float32)
    cmins = np.zeros(N_act, dtype=np.float32)

    for idx_r, r in enumerate(active):
        pid = int(r['playerId']); ci = pid_to_i.get(pid)
        if ci is not None:
            prior_vec = res['prior_vec'][ci]; prior_mpg, has_p, pw = res['prior_meta'][ci]
            epm_pf = res['epm_pf'][ci]; h_len = int(res['seq_len'][ci])
            cseq = [(int(res['seq_ords'][ci, k]), res['seq_vals'][ci, k]) for k in range(h_len)]
        else:
            prior_vec = el.ROOK_PRIOR; prior_mpg, has_p, pw = 18.0, 0.0, 0.0
            epm_pf = np.zeros(10, dtype=np.float32); cseq = []
        pseq = sorted(by_pid.get(pid, []), key=lambda x: (x[0], x[1]))
        c_min = 0.0; c_acc = np.zeros(15, np.float64)
        for row in pseq:
            (d_ord, gid, mn, gs, pts, ast, orb, drb, stl, blk, tov, pf_, fga, fta, fg3m, fg3a, pm, on_off, opp_net) = row
            c_min += mn; c_acc += np.array([gs, pts, ast, orb, drb, stl, blk, tov, pf_, fg3m, fg3a, pm, on_off, fga, fta], np.float64)
            dts_g = 2.0 * (fga + 0.44 * fta); ts_g = (pts / dts_g) if dts_g > 0 else 0.55
            gv = np.array([mn/36.0, gs/15.0, pts/20.0, ast/6.0, orb/3.0, drb/7.0, stl/2.0, blk/2.0, tov/3.0, pf_/4.0, fg3m/3.0, fg3a/7.0, ts_g-0.55, pm/15.0, on_off/12.0, opp_net/10.0], dtype=np.float32)
            cseq.append((d_ord, gv))
        cmins[idx_r] = c_min
        if c_min > 0:
            f36 = 36.0 / c_min; c_dts = 2.0 * (c_acc[13] + 0.44 * c_acc[14]); c_ts = (c_acc[1] / c_dts) if c_dts > 0 else 0.55
            cur_v = np.concatenate([c_acc[:13] * f36, [c_ts]]).astype(np.float32); cur_mpg = c_min / max(1, len(pseq))
        else:
            cur_v = prior_vec.copy(); cur_mpg = prior_mpg
        age = float(2026 - dob[pid]) if pid in dob else 25.0
        a_raw = (age - 25.5) / 4.0
        a_soft = min(a_raw, 2.125) + 0.35 * max(0.0, a_raw - 2.125)
        stat_mat[idx_r, :37] = np.concatenate([prior_vec, cur_v, [prior_mpg/36.0, cur_mpg/36.0, has_p, pw/10.0, math.log1p(c_min)/8.0, float(len(pseq))/82.0, a_soft, min(a_soft*a_soft, 4.5), 0.0]]).astype(np.float32)
        stat_mat[idx_r, 37:] = epm_pf
        recent = cseq[-40:]; off = 40 - len(recent)
        for k, (pd_ord, gv) in enumerate(recent):
            dt_days = min(180.0, max(1.0, float(ref_ord - pd_ord)))
            seq_mat[idx_r, off + k, :16] = gv; seq_mat[idx_r, off + k, 16] = math.log1p(dt_days) / 5.0; seq_mat[idx_r, off + k, 17] = 1.0
    return res, active, t_net, stat_mat, seq_mat, cmins


def infer_arm_live(arm_name, weights_dir, fam_stats_path, mu, sd, stat_use, seq_mat, active, t_net, old_live, pid_to_i, we=0.40):
    fams = ['DecayResNet', 'DecaySwiGLU', 'DecayTCNMix']
    fs = json.loads(Path(fam_stats_path).read_text(encoding='utf-8'))
    sn = np.clip((stat_use - mu[None, :]) / sd[None, :], -6.0, 6.0).astype(np.float32)
    sq_t = torch.from_numpy(seq_mat); st_t = torch.from_numpy(sn)
    fg, fe = [], []
    with torch.no_grad():
        for fam in fams:
            outs = []
            for s in range(5):
                m = T344.make_model(fam, 18, 47, 40)
                m.load_state_dict(torch.load(Path(weights_dir) / f'{fam}_s{s}.pt', map_location='cpu'))
                m.eval()
                outs.append(m(sq_t, st_t).numpy())
            om = np.mean(outs, axis=0)
            fg.append((om[:, 0] - fs[fam]['g_mu']) / fs[fam]['g_sd'])
            fe.append((om[:, 1] - fs[fam]['e_mu']) / fs[fam]['e_sd'])
    zg = np.mean(fg, axis=0); ze = np.mean(fe, axis=0)
    z_all = (1.0 - we) * zg + we * ze
    ovr_mu, ovr_sd = old_live.mean(), old_live.std() + 1e-6
    arm_ovr = ovr_mu + (z_all - z_all.mean()) / (z_all.std() + 1e-6) * ovr_sd

    t_vals = [t_net[int(r['playerId'])] for r in active if int(r['playerId']) in t_net]
    t_mu, t_sd = np.mean(t_vals), np.std(t_vals) + 1e-6
    t_ovrs = {p: ovr_mu + (v - t_mu) / t_sd * ovr_sd for p, v in t_net.items()}

    out = []
    for i, r in enumerate(active):
        pid = int(r['playerId']); gp_r = int(r.get('N') or 0); mn26 = float(r.get('MIN26') or 0)
        has_hist = pid in pid_to_i
        old_o = float(old_live[i]); e_val = float(arm_ovr[i]); t_val = t_ovrs.get(pid)
        if t_val is not None:
            if has_hist:
                wc, wt, ws = (0.40, 0.15, 0.45) if gp_r > 0 else (0.45, 0.15, 0.40)
            else:
                ws = 0.45 * min(1.0, (mn26 + 100.0) / 450.0); wt = 0.15 * min(1.0, mn26 / 300.0); wc = 1.0 - ws - wt
            new_o = max(40.0, wc * old_o + wt * t_val + ws * e_val)
        else:
            w = 0.45 if has_hist else 0.45 * min(1.0, (mn26 + 100.0) / 450.0)
            new_o = max(40.0, (1.0 - w) * old_o + w * e_val)
        if gp_r == 0 and new_o > old_o:
            new_o = old_o
        out.append((new_o, r['name'], pid, old_o, e_val, gp_r))
    out.sort(key=lambda x: -x[0])
    return {x[1]: (idx + 1, x[0], x[3], x[4], x[5]) for idx, x in enumerate(out)}, out


def _build_live_epm_stat(stat_mat, ridge_path, cmins, young_z=None):
    st = stat_mat.copy()
    rd = json.loads(Path(ridge_path).read_text(encoding='utf-8'))
    x_box = np.concatenate([st[:, 14:28], st[:, 29:30]], axis=1).astype(np.float64)
    x_std = np.clip((x_box - np.array(rd['x_mu'])) / np.array(rd['x_sd']), -6.0, 6.0)
    cur_hat = (x_std @ np.array(rd['coef']) + rd['intercept']).astype(np.float32)
    has_any = (st[:, 46] > 0.5)
    mn_raw = np.where(has_any, st[:, 39] * 5.0, -1.0).astype(np.float32)
    cur_hat = np.where(cmins > 0.0, cur_hat, mn_raw)
    w_cur = (cmins / (cmins + 400.0)).astype(np.float32)
    blended = w_cur * cur_hat + (1.0 - w_cur) * mn_raw
    st[:, 34] = young_z.astype(np.float32) if young_z is not None else (np.clip(cur_hat, -10.0, 12.0) / 5.0)
    st[:, 35] = np.clip(w_cur * (cur_hat - mn_raw), -8.0, 8.0) / 5.0
    st[:, 45] = np.clip(blended, -10.0, 12.0) / 5.0
    return st


def live_preview():
    res, active, t_net, stat_mat, seq_mat, cmins = build_live_2026_12_01_inputs()
    old_live = np.array([float(r['ovr']) - float(r.get('e334Bonus') or 0) for r in active], dtype=np.float64)
    pid_to_i = res['pid_to_i']; dob = res['dob']
    ages = np.array([float(2026 - dob[int(r['playerId'])]) if int(r['playerId']) in dob else 25.0 for r in active], dtype=np.float32)
    young_z = np.maximum(0.0, 26.0 - ages) / 4.0

    b_map, b_list = infer_arm_live('BASE', ROOT / 'reports/E335-player-structural-fix/weights_prod',
                                   ROOT / 'reports/E334-player-super-ens/e334_fam_stats.json',
                                   res['mu'], res['sd'], stat_mat, seq_mat, active, t_net, old_live, pid_to_i, we=0.40)

    st1 = stat_mat.copy()
    st1[:, 34] = 0.0; st1[:, 35] = 0.0; st1[:, 45] = 0.0
    ns1 = np.load(E344_DIR / 'no_age/weights_prod/norm_stats.npz')
    a1_map, a1_list = infer_arm_live('NO_AGE', E344_DIR / 'no_age/weights_prod',
                                     E344_DIR / 'no_age/weights_prod/fam_stats.json',
                                     ns1['mu'], ns1['sd'], st1, seq_mat, active, t_net, old_live, pid_to_i, we=0.40)

    st2 = _build_live_epm_stat(stat_mat, E344_DIR / 'no_age_live_epm/weights_prod/ridge_live_epm.json', cmins)
    ns2 = np.load(E344_DIR / 'no_age_live_epm/weights_prod/norm_stats.npz')
    a2_map, a2_list = infer_arm_live('NO_AGE_LIVE_EPM', E344_DIR / 'no_age_live_epm/weights_prod',
                                     E344_DIR / 'no_age_live_epm/weights_prod/fam_stats.json',
                                     ns2['mu'], ns2['sd'], st2, seq_mat, active, t_net, old_live, pid_to_i, we=0.40)

    st3 = _build_live_epm_stat(stat_mat, E344_DIR / 'no_old_live_epm/weights_prod/ridge_live_epm.json', cmins, young_z=young_z)
    ns3 = np.load(E344_DIR / 'no_old_live_epm/weights_prod/norm_stats.npz')
    a3_map, a3_list = infer_arm_live('NO_OLD_LIVE_EPM', E344_DIR / 'no_old_live_epm/weights_prod',
                                     E344_DIR / 'no_old_live_epm/weights_prod/fam_stats.json',
                                     ns3['mu'], ns3['sd'], st3, seq_mat, active, t_net, old_live, pid_to_i, we=0.40)

    names = [
        'Stephen Curry', 'Kawhi Leonard', 'Jimmy Butler III', 'Kevin Durant', 'LeBron James',
        'Cooper Flagg', 'Zion Williamson', 'Victor Wembanyama', 'Nikola Jokić',
        'Shai Gilgeous-Alexander', 'Donovan Mitchell', 'Anthony Edwards', 'Franz Wagner',
        'Chet Holmgren', 'Cade Cunningham', 'Isaiah Joe', 'Desmond Bane', 'Kevin Porter Jr.'
    ]
    print('\n=== Table 2: 2026-12-01 Live Preview (DEC40_wE40 + E336_N0_CAP=1) ===')
    print(f"{'Name':<24} | {'BASE (Rk/OVR/mdl)':<18} | {'NO_AGE':<18} | {'NO_AGE+EPM':<18} | {'NO_OLD+EPM':<18}")
    for nm in names:
        b = b_map[nm]; a1 = a1_map[nm]; a2 = a2_map[nm]; a3 = a3_map[nm]
        print(f"{nm:<24} | #{b[0]:>2} {b[1]:5.1f} ({b[3]:5.1f}) | #{a1[0]:>2} {a1[1]:5.1f} ({a1[3]:5.1f}) | #{a2[0]:>2} {a2[1]:5.1f} ({a2[3]:5.1f}) | #{a3[0]:>2} {a3[1]:5.1f} ({a3[3]:5.1f})")

    print('\n=== Top 15: ARM3_NO_OLD_LIVE_EPM ===')
    print(', '.join(f'#{i+1} {x[1]}({x[0]:.1f})' for i, x in enumerate(a3_list[:15])))


if __name__ == '__main__':
    four_gate_table()
    live_preview()
