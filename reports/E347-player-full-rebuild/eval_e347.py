"""E-347 四關盲測稽核＋2026-12-01 實戰預覽：對照目前線上 E-344 (no_old_live_epm) vs E-347 (52-col 4-fam 20-model 徹底重建張量)。"""
import csv, importlib.util, json, math, sys
from collections import defaultdict
import datetime as dt
from pathlib import Path
import numpy as np
import torch
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
E347_DIR = Path(__file__).resolve().parent
E344_DIR = ROOT / 'reports/E344-player-noage-liveepm'
sys.path.insert(0, str(ROOT / 'reports/ovr-inseason-2026-27/live'))
sys.path.insert(0, str(E344_DIR))

_sp = importlib.util.spec_from_file_location('e269_eval', ROOT / 'reports/E269-def-coef-pooling/e269_eval.py')
X269 = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(X269)
P269 = X269.P

import e334_ovr_live as el
import eval_e344 as EV344
import train_ea as TEA


def build_52col_live(stat_47, cmins, ages, res_cache, active, ridge_path):
    rd = json.loads(Path(ridge_path).read_text(encoding='utf-8'))
    n = len(stat_47)
    young_z = np.maximum(0.0, 26.0 - ages) / 4.0

    # Recover exact prior mo/md/mn/log_w/trend/mx_n from e334_live_cache epm_pf (multi_O/5, multi_D/5, multi_net/5, log_w, last1/5, has_l1, trend/5, mx_n/5, ..., has_any)
    has_any = (stat_47[:, 46] > 0.5)
    pO = np.where(has_any, stat_47[:, 37] * 5.0, -0.5).astype(np.float32)
    pD = np.where(has_any, stat_47[:, 38] * 5.0, -0.5).astype(np.float32)
    pN = np.where(has_any, stat_47[:, 39] * 5.0, -1.0).astype(np.float32)
    log_w = stat_47[:, 40]
    trend = stat_47[:, 43] * 5.0
    mx_n = np.where(has_any, stat_47[:, 44] * 5.0, -1.0).astype(np.float32)

    x_box = np.concatenate([stat_47[:, 14:28], stat_47[:, 29:30]], axis=1).astype(np.float64)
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

    st52 = np.zeros((n, 52), dtype=np.float32)
    st52[:, :34] = stat_47[:, :34]
    st52[:, 34] = young_z
    st52[:, 35] = stat_47[:, 36]
    st52[:, 36] = (pO * fade) / 5.0
    st52[:, 37] = (pD * fade) / 5.0
    st52[:, 38] = (pN * fade) / 5.0
    st52[:, 39] = np.clip(hats['O'], -8.0, 10.0) / 5.0
    st52[:, 40] = np.clip(hats['D'], -8.0, 10.0) / 5.0
    st52[:, 41] = np.clip(hats['net'], -10.0, 12.0) / 5.0
    st52[:, 42] = np.clip(bO, -8.0, 10.0) / 5.0
    st52[:, 43] = np.clip(bD, -8.0, 10.0) / 5.0
    st52[:, 44] = np.clip(bN, -10.0, 12.0) / 5.0
    st52[:, 45] = np.clip(w_cur * (hats['O'] - pO), -6.0, 6.0) / 5.0
    st52[:, 46] = np.clip(w_cur * (hats['D'] - pD), -6.0, 6.0) / 5.0
    st52[:, 47] = np.clip(w_cur * (hats['net'] - pN), -8.0, 8.0) / 5.0
    st52[:, 48] = log_w
    st52[:, 49] = (trend * fade) / 5.0
    st52[:, 50] = (mx_n * fade) / 5.0
    st52[:, 51] = w_cur
    return st52


def four_gate_compare():
    cur24 = json.load(open(ROOT / 'reports/E287-offdef-align-t/cur-2024-25.json', encoding='utf-8'))
    t24 = EV344.z_map(EV344.load_t_net('2024-25'))
    c24 = EV344.z_map({int(p): float(v['ovr']) for p, v in cur24.items()})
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
    t25 = EV344.z_map(EV344.load_t_net('2025-26'))
    c25 = EV344.z_map({nm2pid[P269.norm(r['name'])]: float(r['ovr']) for r in card25 if P269.norm(r['name']) in nm2pid})
    helps = [float(r['help']) for r in card25 if float(r.get('MIN') or 0) >= 500 and r.get('help')]
    help_p75 = float(np.percentile(helps, 75))

    print('=== Table 1: 2025-26 Blind 4-Gate (E-344 live vs E-347 52-col 4-fam) ===')
    print(f"{'Variant':<42} | {'EPM*W':>6} {'Brier':>7} {'NextRho':>7} {'2K27':>6} {'Rim30':>5}")
    for sname, npz_p in [
        ('E344_NO_OLD (live, 3-fam)', E344_DIR / 'no_old_live_epm/blind25/blind25_preds.npz'),
        ('E347_FULL52 (4-fam 52-col)', E347_DIR / 'blind25/blind25_preds.npz'),
    ]:
        d = np.load(npz_p)
        va_meta, va_g, va_e = d['va_meta'], d['va_g'], d['va_e']
        te_meta, te_g, te_e, y1_te = d['meta_te'], d['te_g'], d['te_e'], d['y1_te']
        m25 = (te_meta[:, 0] == 11); mt25, y1_25 = te_meta[m25], y1_te[m25]
        for mode, wc, wt, ws, we in [
            ('RAW_wE60', 0.00, 0.00, 1.00, 0.60),
            ('RAW_wE40', 0.00, 0.00, 1.00, 0.40),
            ('DEC40_wE40', 0.40, 0.15, 0.45, 0.40),
        ]:
            va_m = (1 - we) * va_g + we * va_e; te_m = (1 - we) * te_g + we * te_e
            s24 = {int(va_meta[i, 1]): float(va_m[i]) for i in range(len(va_meta))}
            s25 = {int(te_meta[i, 1]): float(te_m[i]) for i in range(len(te_meta)) if int(te_meta[i, 0]) == 11}
            x_oos = np.array([wc * c24.get(p, -0.5) + wt * t24.get(p, c24.get(p, -0.5)) + ws * s24.get(p, c24.get(p, -0.5)) for p in pids24])
            r_oos = float(spearmanr(x_oos, y25)[0])
            scored = []
            for r in card25:
                nm = P269.norm(r['name']); pid = nm2pid.get(nm)
                if pid is None: continue
                sc = wc * c25.get(pid, -0.5) + wt * t25.get(pid, c25.get(pid, -0.5)) + ws * s25.get(pid, c25.get(pid, -0.5))
                scored.append((sc, nm, float(r.get('MIN') or 0), (r['pos'] in ('C', 'PF')) and (float(r.get('help') or 0) >= help_p75)))
            scored.sort(key=lambda x: -x[0])
            rim30 = sum(1 for x in scored[:30] if x[3])
            r_2k = float(spearmanr([x[0] for x in scored if x[2] >= 500 and x[1] in k2_ovr], [k2_ovr[x[1]] for x in scored if x[2] >= 500 and x[1] in k2_ovr])[0])
            pred = np.array([wc * c24.get(int(mt25[i, 1]), -0.5) + wt * t24.get(int(mt25[i, 1]), c24.get(int(mt25[i, 1]), -0.5)) + ws * te_m[m25][i] for i in range(len(mt25))])
            r1 = float(spearmanr(pred, y1_25).statistic)
            by_g = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, -1])
            for i in range(len(pred)):
                gid, ih, mn, w = int(mt25[i, 2]), int(mt25[i, 4]), float(mt25[i, 5]), int(mt25[i, 6])
                g = by_g[gid]
                if ih == 1: g[0] += pred[i] * mn; g[1] += mn; g[4] = w
                else: g[2] += pred[i] * mn; g[3] += mn
            diffs, ys = [], []
            for g in by_g.values():
                if g[1] >= 180 and g[3] >= 180 and g[4] in (0, 1): diffs.append(g[0] / g[1] - g[2] / g[3]); ys.append(g[4])
            diffs, ys = np.array(diffs), np.array(ys); probs = np.zeros(len(diffs))
            for f in range(5):
                te_f = (np.arange(len(diffs)) % 5 == f); tr_f = ~te_f; a, b = 0.0, 0.25
                for _ in range(15):
                    p = 1.0 / (1.0 + np.exp(-np.clip(a + b * diffs[tr_f], -20, 20))); w_ = p * (1 - p) + 1e-6
                    g0 = (p - ys[tr_f]).sum(); g1 = ((p - ys[tr_f]) * diffs[tr_f]).sum()
                    h00 = w_.sum(); h01 = (w_ * diffs[tr_f]).sum(); h11 = (w_ * diffs[tr_f] * diffs[tr_f]).sum() + 1e-4
                    det = h00 * h11 - h01 * h01; a -= (h11 * g0 - h01 * g1) / det; b -= (-h01 * g0 + h00 * g1) / det
                probs[te_f] = 1.0 / (1.0 + np.exp(-np.clip(a + b * diffs[te_f], -20, 20)))
            brier = float(np.mean((probs - ys) ** 2))
            print(f"{sname + ' | ' + mode:<42} | {r_oos:.4f} {brier:.5f} {r1:7.4f} {r_2k:.4f} {rim30:5d}")


def live_compare():
    res, active, t_net, stat_mat, seq_mat, cmins = EV344.build_live_2026_12_01_inputs()
    old_live = np.array([float(r['ovr']) - float(r.get('e334Bonus') or 0) for r in active], dtype=np.float64)
    pid_to_i = res['pid_to_i']; dob = res['dob']
    ages = np.array([float(2026 - dob[int(r['playerId'])]) if int(r['playerId']) in dob else 25.0 for r in active], dtype=np.float32)
    young_z = np.maximum(0.0, 26.0 - ages) / 4.0

    # E-344 live
    st344 = EV344._build_live_epm_stat(stat_mat, E344_DIR / 'no_old_live_epm/weights_prod/ridge_live_epm.json', cmins, young_z=young_z)
    ns344 = np.load(E344_DIR / 'no_old_live_epm/weights_prod/norm_stats.npz')
    m344, _ = EV344.infer_arm_live('E344', E344_DIR / 'no_old_live_epm/weights_prod',
                                     E344_DIR / 'no_old_live_epm/weights_prod/fam_stats.json',
                                     ns344['mu'], ns344['sd'], st344, seq_mat, active, t_net, old_live, pid_to_i, we=0.40)

    # E-347 52-col 4-fam
    st52 = build_52col_live(stat_mat, cmins, ages, res, active, E347_DIR / 'weights_prod/ridge_live_epm_3head.json')
    ns347 = np.load(E347_DIR / 'weights_prod/norm_stats.npz')
    fs347 = json.loads((E347_DIR / 'weights_prod/fam_stats.json').read_text(encoding='utf-8'))
    sn = np.clip((st52 - ns347['mu'][None, :]) / ns347['sd'][None, :], -6.0, 6.0).astype(np.float32)
    sq_t = torch.from_numpy(seq_mat); st_t = torch.from_numpy(sn)
    fg, fe = [], []
    with torch.no_grad():
        for fam in ['DecayResNet', 'DecaySwiGLU', 'DecayTCNMix', 'DecayAttnNet']:
            outs = []
            for s in range(5):
                m = TEA.make_model(fam, 18, 52, 40)
                m.load_state_dict(torch.load(E347_DIR / f'weights_prod/{fam}_s{s}.pt', map_location='cpu'))
                m.eval(); outs.append(m(sq_t, st_t).numpy())
            om = np.mean(outs, axis=0)
            fg.append((om[:, 0] - fs347[fam]['g_mu']) / fs347[fam]['g_sd'])
            fe.append((om[:, 1] - fs347[fam]['e_mu']) / fs347[fam]['e_sd'])
    zg = np.mean(fg, axis=0); ze = np.mean(fe, axis=0)
    z_all = 0.60 * zg + 0.40 * ze
    ovr_mu, ovr_sd = old_live.mean(), old_live.std() + 1e-6
    arm_ovr = ovr_mu + (z_all - z_all.mean()) / (z_all.std() + 1e-6) * ovr_sd
    t_vals = [t_net[int(r['playerId'])] for r in active if int(r['playerId']) in t_net]
    t_mu, t_sd = np.mean(t_vals), np.std(t_vals) + 1e-6
    t_ovrs = {p: ovr_mu + (v - t_mu) / t_sd * ovr_sd for p, v in t_net.items()}

    out = []
    for i, r in enumerate(active):
        pid = int(r['playerId']); gp_r = int(r.get('N') or 0); mn26 = float(r.get('MIN26') or 0)
        has_hist = pid in pid_to_i; old_o = float(old_live[i]); e_val = float(arm_ovr[i]); t_val = t_ovrs.get(pid)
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
    m347 = {x[1]: (idx + 1, x[0], x[3], x[4], x[5]) for idx, x in enumerate(out)}

    names = [
        'Stephen Curry', 'Kawhi Leonard', 'Jimmy Butler III', 'Kevin Durant', 'LeBron James',
        'Cooper Flagg', 'Zion Williamson', 'Victor Wembanyama', 'Nikola Jokić',
        'Shai Gilgeous-Alexander', 'Donovan Mitchell', 'Anthony Edwards', 'Franz Wagner',
        'Chet Holmgren', 'Cade Cunningham', 'Isaiah Joe', 'Desmond Bane', 'Kevin Porter Jr.'
    ]
    print('\n=== Table 2: 2026-12-01 Live Preview (E344_live vs E347_FULL52) ===')
    print(f"{'Name':<24} | {'E344_live (Rk/OVR/mdl)':<22} | {'E347_52col (Rk/OVR/mdl)'}")
    for nm in names:
        a = m344[nm]; b = m347[nm]
        print(f"{nm:<24} | #{a[0]:>2} {a[1]:5.1f} ({a[3]:5.1f})       | #{b[0]:>2} {b[1]:5.1f} ({b[3]:5.1f})")
    print('\n=== Top 15: E347_FULL52 ===')
    print(', '.join(f'#{i+1} {x[1]}({x[0]:.1f})' for i, x in enumerate(out[:15])))


if __name__ == '__main__':
    four_gate_compare()
    live_compare()
