"""E-336 Track 1：球員 OVR 架構去舊卡包袱（E-335 序列 ＋ E-333 T-swap 攻防換人值為主、舊底卡降權至 0%～25%）。
同步驗證：
  1. 2025-26 嚴格盲測四關（OOS 下季 EPM*W、2K27 OVR、前 30 護框長人、滾動 GameBrier）
  2. 2026-27 本季（2026-11-27）Top 10 ＋ 10 位指定球員（Steph/KAT/Cade/LaMelo/Joe/KPJ/Bane/Flagg/Franz/Mitchell）實際排名變化。"""
import csv, importlib.util, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'reports/ovr-inseason-2026-27/live'))
_sp = importlib.util.spec_from_file_location('e269_eval', ROOT / 'reports/E269-def-coef-pooling/e269_eval.py')
X269 = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(X269)
P269 = X269.P


def z_map(d):
    vals = np.array(list(d.values()), float)
    return {k: (v - float(vals.mean())) / float(vals.std() + 1e-6) for k, v in d.items()}


def load_t_net(season):
    sw = json.load(open(ROOT / f'reports/E314-multiseason-decomposed/work/swap-D_add-{season}.json', encoding='utf-8'))
    return {int(p): float(sw['ownPts100'][p]) - float(sw['oppPts100'][p]) for p in sw['ownPts100']}


def main():
    # ===== Part 1: 2025-26 嚴格盲測四關（對照不同舊卡權重 w_card = 1.0 / 0.55 / 0.25 / 0.15 / 0.00） =====
    d32 = np.load(ROOT / 'reports/E332-player-multiepm-decay/work/e332_test_preds.npz')
    va_meta, va_g, va_e = d32['va_meta'], d32['va_g'], d32['va_e']
    te_meta, te_g, te_e = d32['meta_te'], d32['te_g'], d32['te_e']
    y1_te, y5_te = d32['y1_te'], d32['y5_te']
    va_m60 = 0.40 * va_g + 0.60 * va_e
    te_m60 = 0.40 * te_g + 0.60 * te_e
    s24 = {int(va_meta[i, 1]): float(va_m60[i]) for i in range(len(va_meta))}
    s25 = {int(te_meta[i, 1]): float(te_m60[i]) for i in range(len(te_meta)) if int(te_meta[i, 0]) == 11}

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

    m25 = (te_meta[:, 0] == 11)
    mt25, m60_25, y1_25 = te_meta[m25], te_m60[m25], y1_te[m25]

    print('=== 1. 2025-26 嚴格盲測四關：降權舊底卡（w_card + w_T + w_Seq = 1） ===')
    configs = [
        ('OLD_CUR (100% card)', 1.00, 0.00, 0.00),
        ('LIVE_NOW (55%C + 45%Seq)', 0.55, 0.00, 0.45),
        ('DEC_25 (25%C + 25%T + 50%Seq)', 0.25, 0.25, 0.50),
        ('DEC_15 (15%C + 30%T + 55%Seq)', 0.15, 0.30, 0.55),
        ('DEC_00 ( 0%C + 35%T + 65%Seq)', 0.00, 0.35, 0.65),
        ('PURE_SEQ (100% Seq)', 0.00, 0.00, 1.00),
    ]
    for name, wc, wt, ws in configs:
        x_oos = np.array([wc * c24.get(p, -0.5) + wt * t24.get(p, c24.get(p, -0.5)) + ws * s24.get(p, c24.get(p, -0.5)) for p in pids24])
        r_oos = float(spearmanr(x_oos, y25)[0])

        scored = []
        for r in card25:
            nm = P269.norm(r['name']); pid = nm2pid.get(nm)
            if pid is None: continue
            sc = wc * c25.get(pid, -0.5) + wt * t25.get(pid, c25.get(pid, -0.5)) + ws * s25.get(pid, c25.get(pid, -0.5))
            is_rim = (r['pos'] in ('C', 'PF')) and (float(r.get('help') or 0) >= help_p75)
            scored.append((sc, r['name'], nm, float(r.get('MIN') or 0), is_rim))
        scored.sort(key=lambda x: -x[0])
        rim30 = sum(1 for x in scored[:30] if x[4])
        xk = [x[0] for x in scored if x[3] >= 500 and x[2] in k2_ovr]
        yk = [k2_ovr[x[2]] for x in scored if x[3] >= 500 and x[2] in k2_ovr]
        r_2k = float(spearmanr(xk, yk)[0])

        pred = np.array([wc * c24.get(int(mt25[i, 1]), -0.5) + wt * t24.get(int(mt25[i, 1]), c24.get(int(mt25[i, 1]), -0.5)) + ws * m60_25[i] for i in range(len(mt25))])
        r1 = float(spearmanr(pred, y1_25).statistic)
        by_g = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, -1])
        for i in range(len(pred)):
            gid = int(mt25[i, 2]); ih = int(mt25[i, 4]); mn = float(mt25[i, 5]); w = int(mt25[i, 6])
            g = by_g[gid]
            if ih == 1: g[0] += pred[i] * mn; g[1] += mn; g[4] = w
            else: g[2] += pred[i] * mn; g[3] += mn
        diffs, ys = [], []
        for g in by_g.values():
            if g[1] >= 180 and g[3] >= 180 and g[4] in (0, 1):
                diffs.append(g[0] / g[1] - g[2] / g[3]); ys.append(g[4])
        diffs = np.array(diffs); ys = np.array(ys)
        probs = np.zeros(len(diffs))
        for f in range(5):
            te = (np.arange(len(diffs)) % 5 == f); tr = ~te
            a, b = 0.0, 0.25
            for _ in range(15):
                p = 1.0 / (1.0 + np.exp(-np.clip(a + b * diffs[tr], -20, 20)))
                w_ = p * (1.0 - p) + 1e-6
                g0 = (p - ys[tr]).sum(); g1 = ((p - ys[tr]) * diffs[tr]).sum()
                h00 = w_.sum(); h01 = (w_ * diffs[tr]).sum(); h11 = (w_ * diffs[tr] * diffs[tr]).sum() + 1e-4
                det = h00 * h11 - h01 * h01
                a -= (h11 * g0 - h01 * g1) / det; b -= (-h01 * g0 + h00 * g1) / det
            probs[te] = 1.0 / (1.0 + np.exp(-np.clip(a + b * diffs[te], -20, 20)))
        brier = float(np.mean((probs - ys) ** 2))
        print(f'  {name:30s} | OOS_EPM*W={r_oos:.4f} GameBrier={brier:.5f} NextRho={r1:.4f} 2K27={r_2k:.4f} Rim30={rim30:2d}')

    # ===== Part 2: 2026-27 本季預覽（用 2026-11-27 ranking + t-swap.json + E-335 live！） =====
    import e334_ovr_live as E
    ldir = ROOT / 'reports/ovr-inseason-2026-27/live/2026-11-27'
    rows = list(csv.DictReader(open(ldir / 'ranking.csv', encoding='utf-8')))
    tswap = json.load(open(ldir / 't-swap.json', encoding='utf-8'))
    t_live = {int(p): float(tswap['ownPts100'][p]) - float(tswap['oppPts100'][p]) for p in tswap['ownPts100']}
    base_ovrs = {}
    for r in rows:
        pid = int(r['playerId'])
        base_ovrs[pid] = float(r['ovr']) - float(r.get('e334Bonus') or 0.0)
        r['_ovr'] = base_ovrs[pid]
    det = E.apply(rows, lambda x: round(x, 1), ROOT / 'data/season-source-2026-27', cutoff='2026-11-27')
    e335_ovrs = {int(p): float(v['e334']) for p, v in det.items()}

    act_pids = [int(r['playerId']) for r in rows if int(r['playerId']) in t_live]
    b_mu = float(np.mean([base_ovrs[p] for p in act_pids])); b_sd = float(np.std([base_ovrs[p] for p in act_pids]) + 1e-6)
    t_mu = float(np.mean([t_live[p] for p in act_pids])); t_sd = float(np.std([t_live[p] for p in act_pids]) + 1e-6)
    t_ovrs = {p: b_mu + (t_live[p] - t_mu) / t_sd * b_sd for p in t_live}

    targets = ['Stephen Curry', 'Karl-Anthony Towns', 'Cade Cunningham', 'LaMelo Ball', 'Isaiah Joe',
               'Kevin Porter Jr.', 'Desmond Bane', 'Cooper Flagg', 'Franz Wagner', 'Donovan Mitchell']
    for label, wc, wt, ws in [
        ('DEC_25 (25%C+25%T+50%E335)', 0.25, 0.25, 0.50),
        ('DEC_15 (15%C+30%T+55%E335)', 0.15, 0.30, 0.55),
        ('DEC_00 (0%C+35%T+65%E335)', 0.00, 0.35, 0.65),
    ]:
        sc_list = []
        for r in rows:
            pid = int(r['playerId'])
            bc = base_ovrs[pid]; bt = t_ovrs.get(pid, bc); bs = e335_ovrs.get(pid, bc)
            sc = wc * bc + wt * bt + ws * bs
            sc_list.append((sc, r['name'], r['team'], r['pos']))
        sc_list.sort(key=lambda x: -x[0])
        rk = {x[1]: (i + 1, round(x[0], 1)) for i, x in enumerate(sc_list)}
        print(f'\n=== 2. 2026-27 預覽：{label} ===')
        print('  Top 10:', ', '.join(f'#{i+1} {x[1]}({x[0]:.1f})' for i, x in enumerate(sc_list[:10])))
        for t in targets:
            print(f'  {t:20s}: #{rk[t][0]:3d} ({rk[t][1]:5.1f})')


if __name__ == '__main__':
    main()
