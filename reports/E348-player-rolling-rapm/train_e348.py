"""E-348 (gpu5090-3): Player 62-col causal rolling PBP Stint RAPM + shrunk On/Off (4-fam 20-model ensemble).

Builds on E-347 (52-col + DecayResNet/DecaySwiGLU/DecayTCNMix/DecayAttnNet) by appending 10 strictly
causal PBP Stint columns [52:62]:
  52: rapm_O / 5
  53: rapm_D / 5
  54: rapm_net / 5
  55: on_net_s / 10
  56: onoff_net_s / 10
  57: on_ortg_rel_s / 10
  58: on_drtg_rel_s / 10
  59: (rapm_net - live_box_net) / 5  (masked to 0 when stint_poss < 30)
  60: log1p(stint_poss) / 9
  61: has_stint (1.0 if stint_poss >= 30 else 0.0)
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.expanduser('~/side_projects/pure_ovr/experiments/e347'))


def attach_rolling_rapm(meta, rapm_npz_path):
    r = np.load(rapm_npz_path)
    rs = r['s_idx'].astype(np.int64)
    rp = r['pid'].astype(np.int64)
    rg = r['game_id'].astype(np.int64)
    rf = r['feats'].astype(np.float32)  # (M, 8)

    r_keys = rs * 10**15 + rp * 10**8 + rg
    order = np.argsort(r_keys)
    r_keys_s = r_keys[order]
    rf_s = rf[order]

    ms = meta[:, 0].astype(np.int64)
    mp = meta[:, 1].astype(np.int64)
    mg = meta[:, 2].astype(np.int64)
    q_keys = ms * 10**15 + mp * 10**8 + mg

    idx = np.searchsorted(r_keys_s, q_keys)
    idx_c = np.clip(idx, 0, len(r_keys_s) - 1)
    matched = (r_keys_s[idx_c] == q_keys)

    out = np.zeros((len(meta), 8), dtype=np.float32)
    out[matched] = rf_s[idx_c[matched]]

    has_stint_season = (ms != 7)  # 2021-22 has no stints.jsonl
    match_rate = float(matched[has_stint_season].mean())
    print(f"[attach_rolling_rapm] total={len(meta)}, matched={int(matched.sum())}, non-21-22 match_rate={match_rate:.4f}", flush=True)
    for s in range(1, 13):
        sm = (ms == s)
        if sm.any():
            nz = (out[sm, 7] >= 30.0).mean()
            print(f"  s={s:2d}: n={int(sm.sum()):5d}, key_match={matched[sm].mean():.4f}, stint>=30={nz:.4f}", flush=True)
    assert match_rate > 0.90, f"Match rate too low: {match_rate:.4f}"
    return out


def build_62col_tensor(tea, stat_raw, tr_mask, eo, ed, en, ew, pdict, rapm_rows):
    """Extend E-347's 52-col tensor to 62 cols with strictly causal rolling PBP Stint RAPM + On/Off."""
    import math
    n = len(stat_raw)
    age_orig = stat_raw[:, 34] * 4.0 + 25.5
    young_z = np.maximum(0.0, 26.0 - age_orig) / 4.0
    c_min = np.expm1(np.clip(stat_raw[:, 32], 0.0, 2.0) * 8.0)

    x_box = np.concatenate([stat_raw[:, 14:28], stat_raw[:, 29:30]], axis=1).astype(np.float64)
    fit_mask = tr_mask & (ew > 0) & (c_min >= 200.0)
    w_fit = (ew[fit_mask] * np.minimum(1.0, c_min[fit_mask] / 1000.0)).astype(np.float64)
    x_mu = np.average(x_box[fit_mask], axis=0, weights=w_fit)
    x_var = np.average((x_box[fit_mask] - x_mu) ** 2, axis=0, weights=w_fit)
    x_sd = np.sqrt(x_var) + 1e-6

    xf = (x_box[fit_mask] - x_mu) / x_sd
    alpha = 500.0
    xtwx = xf.T @ (w_fit[:, None] * xf) + alpha * np.eye(xf.shape[1])

    x_all_std = np.clip((x_box - x_mu) / x_sd, -6.0, 6.0)
    hats = {}
    ridge_heads = {}
    for key, y_arr, p_arr in [('O', eo, pdict['mo']), ('D', ed, pdict['md']), ('net', en, pdict['mn'])]:
        yf = y_arr[fit_mask].astype(np.float64)
        y_mean = float(np.average(yf, weights=w_fit))
        coef = np.linalg.solve(xtwx, xf.T @ (w_fit * (yf - y_mean)))
        ch = (x_all_std @ coef + y_mean).astype(np.float32)
        hats[key] = np.where(c_min > 0.0, ch, p_arr)
        ridge_heads[key] = {'coef': [float(v) for v in coef], 'intercept': y_mean}

    w_cur = (c_min / (c_min + 350.0)).astype(np.float32)
    fade = 1.0 - w_cur
    bO = w_cur * hats['O'] + fade * pdict['mo']
    bD = w_cur * hats['D'] + fade * pdict['md']
    bN = w_cur * hats['net'] + fade * pdict['mn']

    stat_62 = np.zeros((n, 62), dtype=np.float32)
    stat_62[:, :34] = stat_raw[:, :34]
    stat_62[:, 34] = young_z
    stat_62[:, 35] = stat_raw[:, 36]
    stat_62[:, 36] = (pdict['mo'] * fade) / 5.0
    stat_62[:, 37] = (pdict['md'] * fade) / 5.0
    stat_62[:, 38] = (pdict['mn'] * fade) / 5.0
    stat_62[:, 39] = np.clip(hats['O'], -8.0, 10.0) / 5.0
    stat_62[:, 40] = np.clip(hats['D'], -8.0, 10.0) / 5.0
    stat_62[:, 41] = np.clip(hats['net'], -10.0, 12.0) / 5.0
    stat_62[:, 42] = np.clip(bO, -8.0, 10.0) / 5.0
    stat_62[:, 43] = np.clip(bD, -8.0, 10.0) / 5.0
    stat_62[:, 44] = np.clip(bN, -10.0, 12.0) / 5.0
    stat_62[:, 45] = np.clip(w_cur * (hats['O'] - pdict['mo']), -6.0, 6.0) / 5.0
    stat_62[:, 46] = np.clip(w_cur * (hats['D'] - pdict['md']), -6.0, 6.0) / 5.0
    stat_62[:, 47] = np.clip(w_cur * (hats['net'] - pdict['mn']), -8.0, 8.0) / 5.0
    stat_62[:, 48] = pdict['log_w']
    stat_62[:, 49] = (pdict['trend'] * fade) / 5.0
    stat_62[:, 50] = (pdict['mx_n'] * fade) / 5.0
    stat_62[:, 51] = w_cur

    # Append [52:62] causal PBP Stint RAPM + On/Off
    rO = rapm_rows[:, 0]
    rD = rapm_rows[:, 1]
    rN = rapm_rows[:, 2]
    o_net = rapm_rows[:, 3]
    oo_net = rapm_rows[:, 4]
    o_ortg = rapm_rows[:, 5]
    o_drtg = rapm_rows[:, 6]
    s_poss = rapm_rows[:, 7]
    has_s = (s_poss >= 30.0).astype(np.float32)

    stat_62[:, 52] = has_s * np.clip(rO, -8.0, 10.0) / 5.0
    stat_62[:, 53] = has_s * np.clip(rD, -8.0, 10.0) / 5.0
    stat_62[:, 54] = has_s * np.clip(rN, -10.0, 12.0) / 5.0
    stat_62[:, 55] = has_s * np.clip(o_net, -25.0, 25.0) / 10.0
    stat_62[:, 56] = has_s * np.clip(oo_net, -25.0, 25.0) / 10.0
    stat_62[:, 57] = has_s * np.clip(o_ortg, -20.0, 20.0) / 10.0
    stat_62[:, 58] = has_s * np.clip(o_drtg, -20.0, 20.0) / 10.0
    stat_62[:, 59] = has_s * np.clip(rN - hats['net'], -10.0, 10.0) / 5.0
    stat_62[:, 60] = np.log1p(np.maximum(0.0, s_poss)) / 9.0
    stat_62[:, 61] = has_s

    ridge_info = {
        'x_mu': [float(v) for v in x_mu],
        'x_sd': [float(v) for v in x_sd],
        'alpha': alpha,
        'k_cur': 350.0,
        'heads': ridge_heads,
        'fit_n': int(fit_mask.sum()),
        'd_stat': 62,
    }
    return stat_62, ridge_info


def run_split(tea, tag, tr_max, va_idx, te_cond, save_dir, seq, stat_raw, y1, y5, meta, eo, ed, en, ew, nen, new, pdict, rapm_rows, dev, seeds=5):
    os.makedirs(save_dir, exist_ok=True)
    tr_mask = (meta[:, 0] >= 1) & (meta[:, 0] <= tr_max)
    va_mask = (meta[:, 0] == va_idx)
    te_mask = te_cond(meta[:, 0])
    new_m = np.where(meta[:, 0] <= tr_max - 1, new, 0.0).astype(np.float32)

    stat_62, ridge_info = build_62col_tensor(tea, stat_raw, tr_mask, eo, ed, en, ew, pdict, rapm_rows)
    mu = stat_62[tr_mask].mean(axis=0, keepdims=True)
    sd = stat_62[tr_mask].std(axis=0, keepdims=True) + 1e-6
    stat_n = np.clip((stat_62 - mu) / sd, -6.0, 6.0)

    tr_idx = np.where(tr_mask)[0]
    g2tr = np.full(len(meta), -1, dtype=np.int64)
    g2tr[tr_idx] = np.arange(len(tr_idx))
    raw_prev = meta[tr_idx, 7].astype(np.int64)
    prev_tr = np.where(raw_prev >= 0, g2tr[np.clip(raw_prev, 0, len(meta) - 1)], -1)

    print(f'=== E-348 {tag} (62-col 4-fam x {seeds} seeds = {4*seeds} models) train={tr_mask.sum()} val={va_mask.sum()} test={te_mask.sum()} ===', flush=True)
    fams = ['DecayResNet', 'DecaySwiGLU', 'DecayTCNMix', 'DecayAttnNet']
    fam_va, fam_te, fam_stats = {}, {}, {}
    for fam in fams:
        t0 = time.time()
        pvas, ptes = [], []
        for s in range(seeds):
            m = tea.train_one(
                fam, 800 + s * 43,
                seq[tr_mask], stat_n[tr_mask], y5[tr_mask],
                eo[tr_mask], ed[tr_mask], en[tr_mask], ew[tr_mask], nen[tr_mask], new_m[tr_mask], prev_tr,
                seq[va_mask], stat_n[va_mask], y5[va_mask], en[va_mask], ew[va_mask], dev
            )
            pvas.append(tea.predict_arr(m, seq[va_mask], stat_n[va_mask], dev))
            ptes.append(tea.predict_arr(m, seq[te_mask], stat_n[te_mask], dev))
            if tag == 'prod26':
                torch.save(m.state_dict(), os.path.join(save_dir, f'{fam}_s{s}.pt'))
        fam_va[fam] = np.mean(pvas, axis=0)
        fam_te[fam] = np.mean(ptes, axis=0)
        fam_stats[fam] = {
            'g_mu': float(fam_va[fam][:, 0].mean()), 'g_sd': float(fam_va[fam][:, 0].std() + 1e-8),
            'e_mu': float(fam_va[fam][:, 1].mean()), 'e_sd': float(fam_va[fam][:, 1].std() + 1e-8),
        }
        print(f'  {fam} done in {round(time.time()-t0)}s', flush=True)

    va_g = np.mean([(fam_va[f][:, 0] - fam_stats[f]['g_mu']) / fam_stats[f]['g_sd'] for f in fams], axis=0).astype(np.float32)
    va_e = np.mean([(fam_va[f][:, 1] - fam_stats[f]['e_mu']) / fam_stats[f]['e_sd'] for f in fams], axis=0).astype(np.float32)
    te_g = np.mean([(fam_te[f][:, 0] - fam_stats[f]['g_mu']) / fam_stats[f]['g_sd'] for f in fams], axis=0).astype(np.float32)
    te_e = np.mean([(fam_te[f][:, 1] - fam_stats[f]['e_mu']) / fam_stats[f]['e_sd'] for f in fams], axis=0).astype(np.float32)

    res_m = {
        'epm': tea.eval_p1(te_e, y1[te_mask], y5[te_mask], meta[te_mask], en[te_mask], ew[te_mask], f'{tag}_epm'),
        'wE40': tea.eval_p1(0.60 * te_g + 0.40 * te_e, y1[te_mask], y5[te_mask], meta[te_mask], en[te_mask], ew[te_mask], f'{tag}_wE40'),
        'wE60': tea.eval_p1(0.40 * te_g + 0.60 * te_e, y1[te_mask], y5[te_mask], meta[te_mask], en[te_mask], ew[te_mask], f'{tag}_wE60'),
        'wE70': tea.eval_p1(0.30 * te_g + 0.70 * te_e, y1[te_mask], y5[te_mask], meta[te_mask], en[te_mask], ew[te_mask], f'{tag}_wE70'),
    }

    if tag == 'blind25':
        np.savez_compressed(
            os.path.join(save_dir, 'blind25_preds.npz'),
            va_meta=meta[va_mask], va_g=va_g, va_e=va_e,
            meta_te=meta[te_mask], te_g=te_g, te_e=te_e,
            y1_te=y1[te_mask], y5_te=y5[te_mask],
        )
        np.savez_compressed(
            os.path.join(os.path.dirname(save_dir), 'preds_blind25.npz'),
            va_meta=meta[va_mask], va_g=va_g, va_e=va_e,
            meta_te=meta[te_mask], te_g=te_g, te_e=te_e,
            y1_te=y1[te_mask], y5_te=y5[te_mask],
        )
    if tag == 'prod26':
        np.savez_compressed(
            os.path.join(os.path.dirname(save_dir), 'preds_prod26.npz'),
            va_meta=meta[va_mask], va_g=va_g, va_e=va_e,
            meta_te=meta[te_mask], te_g=te_g, te_e=te_e,
            y1_te=y1[te_mask], y5_te=y5[te_mask],
        )
        json.dump(fam_stats, open(os.path.join(save_dir, 'fam_stats.json'), 'w'), indent=2)
        np.savez_compressed(os.path.join(save_dir, 'norm_stats.npz'), mu=mu[0].astype(np.float32), sd=sd[0].astype(np.float32))
        json.dump(ridge_info, open(os.path.join(save_dir, 'ridge_live_epm_3head.json'), 'w'), indent=2)
        json.dump({'d_stat': 62, 'seq_dim': int(seq.shape[-1]), 'max_len': int(seq.shape[1]), 'fams': fams, 'seeds': seeds},
                  open(os.path.join(save_dir, 'meta.json'), 'w'), indent=2)
    json.dump(res_m, open(os.path.join(save_dir, 'metrics.json'), 'w'), indent=2)
    return res_m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--epm', required=True)
    ap.add_argument('--rapm', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    import train_ea as tea

    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    d = np.load(args.data)
    stat_raw = d['stat'].astype(np.float32)
    seq = d['seq'].astype(np.float32)
    y1 = d['y1'].astype(np.float32)
    y5 = d['y5'].astype(np.float32)
    meta = d['meta']

    rapm_rows = attach_rolling_rapm(meta, args.rapm)
    by_s = tea.load_epm_all(args.epm)
    eo, ed, en, ew, nen, new, pdict = tea.extract_prior_epm(by_s, meta, decay=0.35)

    m_blind = run_split(tea, 'blind25', 9, 10, lambda s: s >= 11, os.path.join(args.out, 'blind25'),
                        seq, stat_raw, y1, y5, meta, eo, ed, en, ew, nen, new, pdict, rapm_rows, dev, seeds=5)
    m_prod = run_split(tea, 'prod26', 10, 11, lambda s: s == 12, os.path.join(args.out, 'weights_prod'),
                       seq, stat_raw, y1, y5, meta, eo, ed, en, ew, nen, new, pdict, rapm_rows, dev, seeds=5)

    json.dump({'blind25': m_blind, 'prod26': m_prod}, open(os.path.join(args.out, 'summary.json'), 'w'), indent=2)
    print('ALL_DONE_E348', flush=True)


if __name__ == '__main__':
    main()
