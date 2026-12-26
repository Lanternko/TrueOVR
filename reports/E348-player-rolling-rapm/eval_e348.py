"""E-348 四關盲測稽核 + 平滑度 + 2026-27 prod26 + 2026-12-01 實戰預覽：對照 E-347 (52-col) vs E-348 (62-col 因果 Stint RAPM + On/Off)。"""
import csv
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
E348_DIR = Path(__file__).resolve().parent
E347_DIR = ROOT / 'reports/E347-player-full-rebuild'
E344_DIR = ROOT / 'reports/E344-player-noage-liveepm'
sys.path.insert(0, str(ROOT / 'reports/ovr-inseason-2026-27/live'))
sys.path.insert(0, str(E344_DIR))
sys.path.insert(0, str(E347_DIR))

_sp = importlib.util.spec_from_file_location('e269_eval', ROOT / 'reports/E269-def-coef-pooling/e269_eval.py')
X269 = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(X269)
P269 = X269.P

import eval_e344 as EV344
import train_ea as TEA


def build_62col_live(stat_47, cmins, ages, active, ridge_path, latest_rapm_path):
    rd = json.loads(Path(ridge_path).read_text(encoding='utf-8'))
    latest = json.loads(Path(latest_rapm_path).read_text(encoding='utf-8'))
    n = len(stat_47)
    young_z = np.maximum(0.0, 26.0 - ages) / 4.0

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

    st62 = np.zeros((n, 62), dtype=np.float32)
    st62[:, :34] = stat_47[:, :34]
    st62[:, 34] = young_z
    st62[:, 35] = stat_47[:, 36]
    st62[:, 36] = (pO * fade) / 5.0
    st62[:, 37] = (pD * fade) / 5.0
    st62[:, 38] = (pN * fade) / 5.0
    st62[:, 39] = np.clip(hats['O'], -8.0, 10.0) / 5.0
    st62[:, 40] = np.clip(hats['D'], -8.0, 10.0) / 5.0
    st62[:, 41] = np.clip(hats['net'], -10.0, 12.0) / 5.0
    st62[:, 42] = np.clip(bO, -8.0, 10.0) / 5.0
    st62[:, 43] = np.clip(bD, -8.0, 10.0) / 5.0
    st62[:, 44] = np.clip(bN, -10.0, 12.0) / 5.0
    st62[:, 45] = np.clip(w_cur * (hats['O'] - pO), -6.0, 6.0) / 5.0
    st62[:, 46] = np.clip(w_cur * (hats['D'] - pD), -6.0, 6.0) / 5.0
    st62[:, 47] = np.clip(w_cur * (hats['net'] - pN), -8.0, 8.0) / 5.0
    st62[:, 48] = log_w
    st62[:, 49] = (trend * fade) / 5.0
    st62[:, 50] = (mx_n * fade) / 5.0
    st62[:, 51] = w_cur

    for i, r in enumerate(active):
        rec = latest.get(str(int(r['playerId'])))
        if rec is None:
            continue
        s_poss = float(rec.get('stint_poss', 0.0))
        has_s = 1.0 if s_poss >= 30.0 else 0.0
        st62[i, 52] = has_s * np.clip(rec['rapm_O'], -8.0, 10.0) / 5.0
        st62[i, 53] = has_s * np.clip(rec['rapm_D'], -8.0, 10.0) / 5.0
        st62[i, 54] = has_s * np.clip(rec['rapm_net'], -10.0, 12.0) / 5.0
        st62[i, 55] = has_s * np.clip(rec['on_net_s'], -25.0, 25.0) / 10.0
        st62[i, 56] = has_s * np.clip(rec['onoff_net_s'], -25.0, 25.0) / 10.0
        st62[i, 57] = has_s * np.clip(rec['on_ortg_rel_s'], -20.0, 20.0) / 10.0
        st62[i, 58] = has_s * np.clip(rec['on_drtg_rel_s'], -20.0, 20.0) / 10.0
        st62[i, 59] = has_s * np.clip(rec['rapm_net'] - hats['net'][i], -10.0, 10.0) / 5.0
        st62[i, 60] = np.log1p(max(0.0, s_poss)) / 9.0
        st62[i, 61] = has_s
    return st62


def smoothness_metrics(meta_arr, pred_z):
    # Scale z-score into ~OVR units (sd ~ 10 OVR points) to match Track 2 smoothness gate (<=0.8 med, <=2.5 P95)
    scale = 10.0 / (float(np.std(pred_z)) + 1e-8)
    by_p = defaultdict(list)
    for i in range(len(meta_arr)):
        by_p[int(meta_arr[i, 1])].append((int(meta_arr[i, 2]), float(pred_z[i]) * scale))
    deltas = []
    for lst in by_p.values():
        if len(lst) < 2:
            continue
        lst.sort(key=lambda x: x[0])
        for j in range(1, len(lst)):
            deltas.append(abs(lst[j][1] - lst[j - 1][1]))
    if not deltas:
        return 0.0, 0.0
    d = np.array(deltas)
    return float(np.median(d)), float(np.percentile(d, 95))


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

    print('=== Table 1: 2025-26 Blind 4-Gate (E-347 52-col vs E-348 62-col Causal Stint RAPM) ===')
    print(f"{'Variant':<42} | {'EPM*W':>6} {'Brier':>7} {'NextRho':>7} {'Fut5Rho':>7} {'2K27':>6} {'Rim30':>5} {'Med/P95':>9}")
    for sname, npz_p in [
        ('E347_FULL52 (prod, 4-fam)', E347_DIR / 'blind25/blind25_preds.npz'),
        ('E348_RAPM62 (4-fam 62-col)', E348_DIR / 'blind25/blind25_preds.npz'),
    ]:
        d = np.load(npz_p)
        va_meta, va_g, va_e = d['va_meta'], d['va_g'], d['va_e']
        te_meta, te_g, te_e, y1_te, y5_te = d['meta_te'], d['te_g'], d['te_e'], d['y1_te'], d['y5_te']
        m25 = (te_meta[:, 0] == 11)
        mt25, y1_25, y5_25 = te_meta[m25], y1_te[m25], y5_te[m25]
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
                nm = P269.norm(r['name'])
                pid = nm2pid.get(nm)
                if pid is None:
                    continue
                sc = wc * c25.get(pid, -0.5) + wt * t25.get(pid, c25.get(pid, -0.5)) + ws * s25.get(pid, c25.get(pid, -0.5))
                scored.append((sc, nm, float(r.get('MIN') or 0), (r['pos'] in ('C', 'PF')) and (float(r.get('help') or 0) >= help_p75)))
            scored.sort(key=lambda x: -x[0])
            rim30 = sum(1 for x in scored[:30] if x[3])
            r_2k = float(spearmanr([x[0] for x in scored if x[2] >= 500 and x[1] in k2_ovr],
                                   [k2_ovr[x[1]] for x in scored if x[2] >= 500 and x[1] in k2_ovr])[0])

            pred = np.array([wc * c24.get(int(mt25[i, 1]), -0.5) + wt * t24.get(int(mt25[i, 1]), c24.get(int(mt25[i, 1]), -0.5)) + ws * te_m[m25][i] for i in range(len(mt25))])
            r1 = float(spearmanr(pred, y1_25).statistic)
            r5 = float(spearmanr(pred, y5_25).statistic)
            med_d, p95_d = smoothness_metrics(mt25, pred)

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
                te_f = (np.arange(len(diffs)) % 5 == f); tr_f = ~te_f; a, b = 0.0, 0.25
                for _ in range(15):
                    p = 1.0 / (1.0 + np.exp(-np.clip(a + b * diffs[tr_f], -20, 20)))
                    w_ = p * (1 - p) + 1e-6
                    g0 = (p - ys[tr_f]).sum(); g1 = ((p - ys[tr_f]) * diffs[tr_f]).sum()
                    h00 = w_.sum(); h01 = (w_ * diffs[tr_f]).sum(); h11 = (w_ * diffs[tr_f] * diffs[tr_f]).sum() + 1e-4
                    det = h00 * h11 - h01 * h01
                    a -= (h11 * g0 - h01 * g1) / det; b -= (-h01 * g0 + h00 * g1) / det
                probs[te_f] = 1.0 / (1.0 + np.exp(-np.clip(a + b * diffs[te_f], -20, 20)))
            brier = float(np.mean((probs - ys) ** 2))
            print(f"{sname + ' | ' + mode:<42} | {r_oos:.4f} {brier:.5f} {r1:7.4f} {r5:7.4f} {r_2k:.4f} {rim30:5d} {med_d:4.2f}/{p95_d:4.2f}")

    # Prod26 comparison
    m347_p = json.loads((E347_DIR / 'weights_prod/metrics.json').read_text(encoding='utf-8'))
    m348_p = json.loads((E348_DIR / 'weights_prod/metrics.json').read_text(encoding='utf-8'))
    print('\n=== Table 2: 2026-27 Early Blind (prod26 E-347 vs E-348) ===')
    print(f"{'Arm / Blend':<24} | {'NextRho':>7} {'Fut5Rho':>7} {'EPM_Rho':>7} {'GameBrier':>9}")
    for tag, m in [('E-347', m347_p), ('E-348', m348_p)]:
        for k in ['epm', 'wE40', 'wE60']:
            r = m[k]
            epm_r = f"{r['epm_rho']:.4f}" if r.get('epm_rho') is not None else '   nan'
            print(f"{tag + ' ' + k:<24} | {r['next_rho']:7.4f} {r['fut5_rho']:7.4f} {epm_r:>7} {r['game_brier']:9.5f}")


def infer_live_arm(active, old_live, t_net, pid_to_i, sq_t, st_mat, mu, sd, fam_stats, weights_dir, d_stat, we=0.40):
    sn = np.clip((st_mat - mu[None, :]) / sd[None, :], -6.0, 6.0).astype(np.float32)
    st_t = torch.from_numpy(sn)
    fg, fe = [], []
    with torch.no_grad():
        for fam in ['DecayResNet', 'DecaySwiGLU', 'DecayTCNMix', 'DecayAttnNet']:
            outs = []
            for s in range(5):
                m = TEA.make_model(fam, 18, d_stat, 40)
                m.load_state_dict(torch.load(Path(weights_dir) / f'{fam}_s{s}.pt', map_location='cpu'))
                m.eval()
                outs.append(m(sq_t, st_t).numpy())
            om = np.mean(outs, axis=0)
            fg.append((om[:, 0] - fam_stats[fam]['g_mu']) / fam_stats[fam]['g_sd'])
            fe.append((om[:, 1] - fam_stats[fam]['e_mu']) / fam_stats[fam]['e_sd'])
    zg = np.mean(fg, axis=0)
    ze = np.mean(fe, axis=0)
    z_all = (1.0 - we) * zg + we * ze
    ovr_mu, ovr_sd = old_live.mean(), old_live.std() + 1e-6
    arm_ovr = ovr_mu + (z_all - z_all.mean()) / (z_all.std() + 1e-6) * ovr_sd
    t_vals = [t_net[int(r['playerId'])] for r in active if int(r['playerId']) in t_net]
    t_mu, t_sd = np.mean(t_vals), np.std(t_vals) + 1e-6
    t_ovrs = {p: ovr_mu + (v - t_mu) / t_sd * ovr_sd for p, v in t_net.items()}

    out = []
    for i, r in enumerate(active):
        pid = int(r['playerId'])
        gp_r = int(r.get('N') or 0)
        mn26 = float(r.get('MIN26') or 0)
        has_hist = pid in pid_to_i
        old_o = float(old_live[i])
        e_val = float(arm_ovr[i])
        t_val = t_ovrs.get(pid)
        if t_val is not None:
            if has_hist:
                wc, wt, ws = (0.40, 0.15, 0.45) if gp_r > 0 else (0.45, 0.15, 0.40)
            else:
                ws = 0.45 * min(1.0, (mn26 + 100.0) / 450.0)
                wt = 0.15 * min(1.0, mn26 / 300.0)
                wc = 1.0 - ws - wt
            new_o = max(40.0, wc * old_o + wt * t_val + ws * e_val)
        else:
            w = 0.45 if has_hist else 0.45 * min(1.0, (mn26 + 100.0) / 450.0)
            new_o = max(40.0, (1.0 - w) * old_o + w * e_val)
        if gp_r == 0 and new_o > old_o:
            new_o = old_o
        out.append((new_o, r['name'], pid, old_o, e_val, gp_r))
    out.sort(key=lambda x: -x[0])
    return {x[1]: (idx + 1, x[0], x[3], x[4], x[5]) for idx, x in enumerate(out)}, out


def live_compare():
    import eval_e347 as EV347
    res, active, t_net, stat_mat, seq_mat, cmins = EV344.build_live_2026_12_01_inputs()
    old_live = np.array([float(r['ovr']) - float(r.get('e334Bonus') or 0) for r in active], dtype=np.float64)
    pid_to_i = res['pid_to_i']
    dob = res['dob']
    ages = np.array([float(2026 - dob[int(r['playerId'])]) if int(r['playerId']) in dob else 25.0 for r in active], dtype=np.float32)
    sq_t = torch.from_numpy(seq_mat)

    st52 = EV347.build_52col_live(stat_mat, cmins, ages, res, active, E347_DIR / 'weights_prod/ridge_live_epm_3head.json')
    ns347 = np.load(E347_DIR / 'weights_prod/norm_stats.npz')
    fs347 = json.loads((E347_DIR / 'weights_prod/fam_stats.json').read_text(encoding='utf-8'))
    m347, out347 = infer_live_arm(active, old_live, t_net, pid_to_i, sq_t, st52, ns347['mu'], ns347['sd'], fs347, E347_DIR / 'weights_prod', 52)

    st62 = build_62col_live(stat_mat, cmins, ages, active, E348_DIR / 'weights_prod/ridge_live_epm_3head.json', E348_DIR / 'latest_2026_27.json')
    ns348 = np.load(E348_DIR / 'weights_prod/norm_stats.npz')
    fs348 = json.loads((E348_DIR / 'weights_prod/fam_stats.json').read_text(encoding='utf-8'))
    m348, out348 = infer_live_arm(active, old_live, t_net, pid_to_i, sq_t, st62, ns348['mu'], ns348['sd'], fs348, E348_DIR / 'weights_prod', 62)

    names = [
        'Victor Wembanyama', 'Giannis Antetokounmpo', 'Nikola Jokić', 'Luka Dončić', 'Shai Gilgeous-Alexander',
        'Kawhi Leonard', 'Stephen Curry', 'Jimmy Butler III', 'Cooper Flagg', 'Zion Williamson',
        'LeBron James', 'Kevin Durant', 'Donovan Mitchell', 'Anthony Edwards', 'Cade Cunningham',
        'Chet Holmgren', 'Franz Wagner', 'Isaiah Joe', 'Desmond Bane', 'Kevin Porter Jr.'
    ]
    print('\n=== Table 3: 2026-12-01 Live Preview (E347_52col prod vs E348_62col RAPM) ===')
    print(f"{'Name':<24} | {'E347_52 (Rk/OVR/mdl)':<22} | {'E348_62 (Rk/OVR/mdl)':<22} | {'Delta'}")
    for nm in names:
        a = m347[nm]; b = m348[nm]
        print(f"{nm:<24} | #{a[0]:>2} {a[1]:5.1f} ({a[3]:5.1f})       | #{b[0]:>2} {b[1]:5.1f} ({b[3]:5.1f})       | {b[1]-a[1]:+5.1f} (#{a[0]-b[0]:+d})")
    print('\n=== Top 15: E348_62col ===')
    print(', '.join(f'#{i+1} {x[1]}({x[0]:.1f})' for i, x in enumerate(out348[:15])))


if __name__ == '__main__':
    four_gate_compare()
    live_compare()
