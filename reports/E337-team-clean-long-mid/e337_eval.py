"""E-337 Stage-2 評估（4 季 4,910 場嚴格 LOSO）：直接對照 E-321（原始 long/mid）vs E-337（clean threeValue + mid shrinkage）在 C0 / C1 / C2(+Ortho) 的表現。"""
import json, math
from collections import defaultdict
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'reports/E316-t1-loso-gbdt/data'
E321 = ROOT / 'reports/E321-team-scaleup-4fam/work'
E337 = ROOT / 'reports/E337-team-clean-long-mid/work'
SEASONS = ['2022-23', '2023-24', '2024-25', '2025-26']
FAMS = ['M2_age', 'D_add_age', 'SetPool_age', 'Ridge_age']
ALTITUDE_TEAMS = {'DEN', 'UTA'}


def compute_srs(team_games, n_iter=15, reg=10.0):
    teams = list(team_games.keys())
    if not teams: return {}
    raw_mov = {t: sum(m for _, m in team_games[t]) / (len(team_games[t]) + reg) for t in teams}
    opps = {t: [o for o, _ in team_games[t]] for t in teams}
    srs = dict(raw_mov)
    for _ in range(n_iter):
        srs = {t: raw_mov[t] + sum(srs.get(o, 0.0) for o in opps[t]) / (len(opps[t]) + reg) for t in teams}
    return srs


def load_rows():
    rows = []
    for s in SEASONS:
        games = json.load(open(DATA / f't1-games-{s}.json', encoding='utf-8'))['games']
        p321 = json.load(open(E321 / f'loso4f-{s}.json', encoding='utf-8'))['preds']
        p337 = json.load(open(E337 / f'loso_e337-{s}.json', encoding='utf-8'))['preds']

        order = sorted(range(len(games)), key=lambda i: (games[i]['date'], str(games[i].get('gid', i))))
        by_day = defaultdict(list)
        for idx in order: by_day[games[idx]['date'][:10]].append(idx)

        team_hist = defaultdict(list)
        team_lu_sum, team_lu_cnt = defaultdict(float), defaultdict(int)
        ema_net = {hl: defaultdict(float) for hl in (5, 15, 40)}
        ema_w = {hl: defaultdict(float) for hl in (5, 15, 40)}

        for day in sorted(by_day.keys()):
            srs_map = compute_srs(team_hist, n_iter=15, reg=10.0)
            for idx in by_day[day]:
                g = games[idx]; h, a = g['home'], g['away']; hc, ac = g['h_ctx'], g['a_ctx']
                f321 = {k: float(p321[k][idx]) for k in FAMS}
                f337 = {k: float(p337[k][idx]) for k in FAMS}
                lu_today = 0.5 * f337['SetPool_age'] + 0.5 * f337['Ridge_age']
                h_avg = team_lu_sum[h] / max(1, team_lu_cnt[h]) if team_lu_cnt[h] > 0 else 0.0
                a_avg = team_lu_sum[a] / max(1, team_lu_cnt[a]) if team_lu_cnt[a] > 0 else 0.0
                inj_d = lu_today - (h_avg - a_avg) if (team_lu_cnt[h] >= 3 and team_lu_cnt[a] >= 3) else 0.0
                srs_d = srs_map.get(h, 0.0) - srs_map.get(a, 0.0)
                prog = 0.5 * (hc['gp'] + ac['gp']) / 82.0
                emas = {hl: ema_net[hl][h] / (ema_w[hl][h] + 3.0) - ema_net[hl][a] / (ema_w[hl][a] + 3.0) for hl in (5, 15, 40)}
                rows.append({
                    'season': s, 'home': h, 'away': a, 'y': int(g['y']),
                    'f321': f321, 'f337': f337,
                    'b2b_diff': float(ac['b2b'] - hc['b2b']), 'rest_diff': float(hc['rest'] - ac['rest']),
                    'in4_diff': float(ac['g3in4'] - hc['g3in4']), 'road_diff': float(ac['road'] - hc['road']),
                    'alt': 1.0 if g.get('habbr') in ALTITUDE_TEAMS else 0.0,
                    'srs_diff': srs_d, 'prog_srs': prog * srs_d,
                    'injury_delta': inj_d, 'ema5': emas[5], 'ema15': emas[15], 'ema40': emas[40],
                })
            for idx in by_day[day]:
                g = games[idx]; h, a = g['home'], g['away']; m = float(g['diff'])
                team_hist[h].append((a, m)); team_hist[a].append((h, -m))
                lu_today = 0.5 * float(p337['SetPool_age'][idx]) + 0.5 * float(p337['Ridge_age'][idx])
                team_lu_sum[h] += lu_today; team_lu_cnt[h] += 1
                team_lu_sum[a] -= lu_today; team_lu_cnt[a] += 1
                for hl in (5, 15, 40):
                    dec = math.exp(-math.log(2.0) / hl)
                    ema_net[hl][h] = ema_net[hl][h] * dec + m; ema_w[hl][h] = ema_w[hl][h] * dec + 1.0
                    ema_net[hl][a] = ema_net[hl][a] * dec - m; ema_w[hl][a] = ema_w[hl][a] * dec + 1.0
    return rows


def eval_loso(rows, fn, name, C=0.08):
    probs_all, ys_all, by_s = [], [], {}
    for vs in SEASONS:
        tr = [r for r in rows if r['season'] != vs]; va = [r for r in rows if r['season'] == vs]
        X_tr = np.array([fn(r) for r in tr], np.float64); y_tr = np.array([r['y'] for r in tr], np.int32)
        X_va = np.array([fn(r) for r in va], np.float64); y_va = np.array([r['y'] for r in va], np.int32)
        mu = X_tr.mean(0); sd = X_tr.std(0) + 1e-8
        clf = LogisticRegression(C=C, max_iter=500).fit((X_tr - mu) / sd, y_tr)
        p = clf.predict_proba((X_va - mu) / sd)[:, 1]
        by_s[vs] = round(float(np.mean((p - y_va) ** 2)), 5)
        probs_all.append(p); ys_all.append(y_va)
    p_all = np.concatenate(probs_all); y_all = np.concatenate(ys_all)
    brier = float(np.mean((p_all - y_all) ** 2)); acc = float(np.mean((p_all >= 0.5) == y_all))
    wmaes, pos = [], 0
    for vs in SEASONS:
        va = [r for r in rows if r['season'] == vs]
        p = p_all[pos:pos + len(va)]; pos += len(va)
        ew, aw = defaultdict(float), defaultdict(float)
        for r, pi in zip(va, p):
            ew[r['home']] += pi; ew[r['away']] += 1.0 - pi
            aw[r['home']] += r['y']; aw[r['away']] += 1 - r['y']
        wmaes.append(float(np.mean([abs(ew[t] - aw[t]) for t in aw])))
    print(f'[{name:28s}] Brier={brier:.5f} Acc={acc:.4f} WinMAE={float(np.mean(wmaes)):.3f} | ' +
          ' '.join(f'{s[-5:]}:{by_s[s]:.5f}' for s in SEASONS))


def main():
    rows = load_rows()
    sched = lambda r: [r['b2b_diff'], r['rest_diff'], r['in4_diff'], r['road_diff']]
    ortho = lambda r: [r['srs_diff'], r['prog_srs'], r['injury_delta'], r['ema5'], r['ema15'], r['ema40'], r['alt']]

    print('=== 1. 單家族 C0 對照（E-321 原 long/mid vs E-337 修 clean long/mid） ===')
    for f in FAMS:
        eval_loso(rows, lambda r, f=f: [r['f321'][f]], f'E321_{f}', C=0.2)
        eval_loso(rows, lambda r, f=f: [r['f337'][f]], f'E337_{f}', C=0.2)

    print('\n=== 2. 四家族集成 C0 / C1 / C2(+Ortho) ===')
    eval_loso(rows, lambda r: [r['f321'][f] for f in FAMS], 'C0_E321_4fam', C=0.15)
    eval_loso(rows, lambda r: [r['f337'][f] for f in FAMS], 'C0_E337_4fam', C=0.15)
    eval_loso(rows, lambda r: [r['f321'][f] for f in FAMS] + [r['f337'][f] for f in FAMS], 'C0_ENS8_321+337', C=0.08)
    eval_loso(rows, lambda r: [r['f321'][f] for f in FAMS] + sched(r), 'C1_E321+sched', C=0.15)
    eval_loso(rows, lambda r: [r['f337'][f] for f in FAMS] + sched(r), 'C1_E337+sched', C=0.15)
    eval_loso(rows, lambda r: [r['f321'][f] for f in FAMS] + sched(r) + ortho(r), 'C2_E321+Ortho', C=0.08)
    eval_loso(rows, lambda r: [r['f337'][f] for f in FAMS] + sched(r) + ortho(r), 'C2_E337+Ortho', C=0.08)
    eval_loso(rows, lambda r: [r['f321'][f] for f in FAMS] + [r['f337'][f] for f in FAMS] + sched(r) + ortho(r), 'C2_ENS8_321+337+Ortho', C=0.05)


if __name__ == '__main__':
    main()
