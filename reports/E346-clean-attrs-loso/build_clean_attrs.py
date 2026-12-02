"""E-346 Step 1：建置 2021-22～2025-26 五季乾淨 P0 單項能力值並立即驗證指標改善：
  1. `long`   → `threeValue`（產量 × 收縮三分命中率超額，與 E-337 同口徑）
  2. `mid`    → 加上當季非三分出手數 non3_fga（FGA-FG3A）與分鐘數雙重貝葉斯收縮，抑制低出手灌水（如 Joe=99）
  3. `onBall` → 季內 MIN>=200 先對身高線性殘差化移除中鋒針對結構偏差，再混入 deflections36 與 cont3pt36
同時輸出 2024-25→2025-26 跨季穩定度與 2025-26 epm_self (D-EPM) 前後對照！"""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'reports/E227-lineup-transformer-r2'))
import e227_common as E227

OUT = Path(__file__).resolve().parent / 'clean_attrs_5s.json'
SEASONS = [
    ('2021-22', ROOT / 'data/defense-seventh/2021-22/player-games.json'),
    ('2022-23', ROOT / 'data/defense-seventh/2022-23/player-games.json'),
    ('2023-24', ROOT / 'data/defense-seventh/2023-24/player-games.json'),
    ('2024-25', ROOT / 'data/defense-seventh/2024-25/player-games.json'),
    ('2025-26', ROOT / 'data/season-source/player-games.json'),
]


def parse_min(v):
    if v is None or v == '':
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if ':' in v:
        a, b = v.split(':')
        return int(a) + int(b) / 60.0
    return float(v)


def season_box_agg(fp: Path):
    d = json.load(open(fp, encoding='utf-8'))
    d = d.get('data', d)
    rs = d['resultSets'][0] if isinstance(d['resultSets'], list) else d['resultSets']
    H = rs['headers']
    ip, im, ifga, i3m, i3a = H.index('PLAYER_ID'), H.index('MIN'), H.index('FGA'), H.index('FG3M'), H.index('FG3A')
    acc = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])  # min, non3_fga, 3m, 3a
    for r in rs['rowSet']:
        mn = parse_min(r[im])
        if mn <= 0:
            continue
        fga = float(r[ifga] or 0); fg3a = float(r[i3a] or 0); fg3m = float(r[i3m] or 0)
        a = acc[str(int(r[ip]))]
        a[0] += mn
        a[1] += max(0.0, fga - fg3a)
        a[2] += fg3m
        a[3] += fg3a
    return acc


def _z_dict(vals: dict[str, float]):
    arr = np.array(list(vals.values()), dtype=np.float64)
    mu = float(arr.mean()); sd = float(arr.std() + 1e-6)
    return {k: (v - mu) / sd for k, v in vals.items()}, mu, sd


def main():
    tables = {s: E227.load_player_table(s) for s, _ in SEASONS}
    out = {}
    before_tbl = {}
    after_tbl = {}

    for s, fp in SEASONS:
        acc = season_box_agg(fp)
        tot_3m = sum(v[2] for v in acc.values()); tot_3a = sum(v[3] for v in acc.values())
        lg_3p = tot_3m / max(1.0, tot_3a)
        rep_3p = lg_3p - 0.035

        # 1. threeValue raw
        tv_raw = {}
        for pid, (mn, non3, m3, a3) in acc.items():
            if mn >= 20.0:
                p3_shr = (m3 + 120.0 * lg_3p) / (a3 + 120.0)
                tv_raw[pid] = (a3 / mn * 36.0) * (p3_shr - rep_3p)
        tv_pool = [v for pid, v in tv_raw.items() if acc[pid][0] >= 200.0]
        tv_mu = float(np.mean(tv_pool)); tv_sd = float(np.std(tv_pool) + 1e-6)

        # 2. raw mid z-score inside E227 MIN>=200 pool
        tab = tables[s]
        mid_pool = [tab[p]['mid'] for p in tab if p in acc and acc[p][0] >= 200.0 and tab[p].get('mid') is not None]
        mid_mu = float(np.mean(mid_pool)); mid_sd = float(np.std(mid_pool) + 1e-6)

        # 3. onBall height-residualized + hustle (deflections36, cont3pt36)
        ob_pool_pids = [p for p in tab if p in acc and acc[p][0] >= 200.0 and tab[p].get('onBall') is not None and tab[p].get('heightInches') is not None]
        ob_raw = {p: float(tab[p]['onBall']) for p in ob_pool_pids}
        ht_raw = {p: float(tab[p]['heightInches']) for p in ob_pool_pids}
        ob_z, ob_mu, ob_sd = _z_dict(ob_raw)
        ht_z, ht_mu, ht_sd = _z_dict(ht_raw)
        # Fit slope beta strictly within this season's MIN>=200 pool
        xs_h = np.array([ht_z[p] for p in ob_pool_pids])
        ys_o = np.array([ob_z[p] for p in ob_pool_pids])
        beta_h = float(np.dot(xs_h, ys_o) / (np.dot(xs_h, xs_h) + 1e-6))

        def _col_stats(col):
            vs = [float(tab[p][col]) for p in ob_pool_pids if tab[p].get(col) is not None]
            return (float(np.mean(vs)), float(np.std(vs) + 1e-6)) if len(vs) >= 20 else (0.0, 1.0)
        dfl_mu, dfl_sd = _col_stats('deflections36')
        c3_mu, c3_sd = _col_stats('cont3pt36')

        ob_comb_pool = []
        for p in ob_pool_pids:
            res_ob = (float(tab[p]['onBall']) - ob_mu) / ob_sd - beta_h * ((float(tab[p]['heightInches']) - ht_mu) / ht_sd)
            dfl_z = ((float(tab[p]['deflections36']) - dfl_mu) / dfl_sd) if tab[p].get('deflections36') is not None else 0.0
            c3_z = ((float(tab[p]['cont3pt36']) - c3_mu) / c3_sd) if tab[p].get('cont3pt36') is not None else 0.0
            ob_comb_pool.append(0.75 * res_ob + 0.15 * dfl_z + 0.10 * c3_z)
        oc_mu = float(np.mean(ob_comb_pool)); oc_sd = float(np.std(ob_comb_pool) + 1e-6)

        s_out = {}
        all_pids = set(acc.keys()) | set(tab.keys())
        for p in all_pids:
            rec = {}
            a_rec = acc.get(p)
            t_rec = tab.get(p, {})
            if a_rec is not None:
                mn, non3, _, _ = a_rec
                rec['min'] = round(mn, 1)
                rec['non3_fga'] = round(non3, 1)
            if p in tv_raw:
                rec['long_z'] = round(float(np.clip((tv_raw[p] - tv_mu) / tv_sd, -4.0, 4.5)), 4)
            if t_rec.get('mid') is not None and a_rec is not None:
                mid_z = (float(t_rec['mid']) - mid_mu) / mid_sd
                mn, non3, _, _ = a_rec
                w_m = (non3 / (non3 + 150.0)) * (mn / (mn + 400.0))
                rec['mid_z'] = round(float(np.clip(mid_z * w_m, -4.0, 4.0)), 4)
            if t_rec.get('onBall') is not None and t_rec.get('heightInches') is not None:
                res_ob = (float(t_rec['onBall']) - ob_mu) / ob_sd - beta_h * ((float(t_rec['heightInches']) - ht_mu) / ht_sd)
                dfl_z = ((float(t_rec['deflections36']) - dfl_mu) / dfl_sd) if t_rec.get('deflections36') is not None else 0.0
                c3_z = ((float(t_rec['cont3pt36']) - c3_mu) / c3_sd) if t_rec.get('cont3pt36') is not None else 0.0
                comb = (0.75 * res_ob + 0.15 * dfl_z + 0.10 * c3_z - oc_mu) / oc_sd
                mn = a_rec[0] if a_rec is not None else 0.0
                w_ob = mn / (mn + 250.0) if mn > 0 else 0.5
                rec['onBall_z'] = round(float(np.clip(comb * w_ob, -4.0, 4.0)), 4)
            if rec:
                s_out[p] = rec
        out[s] = s_out
        print(f'{s}: n={len(s_out)}, beta_h={beta_h:+.3f}, ob_mu={ob_mu:.1f}, mid_mu={mid_mu:.1f}')

    OUT.write_text(json.dumps(out), encoding='utf-8')
    print('Saved', OUT)

    # Quantitative validation: YoY 2024-25 -> 2025-26 and 2025-26 D-EPM alignment by pos
    epm25 = {int(r['playerId']): float(r['D']) for r in csv.DictReader(open(ROOT / 'data/external-impact/epm_self/epm_2025-26.csv', encoding='utf-8-sig')) if float(r.get('stintPoss') or 0) >= 1000}
    card25 = {r['name']: r for r in csv.DictReader(open(ROOT / 'reports/card-0.3.0/ranking.csv', encoding='utf-8-sig'))}
    pos_map = {str(r['playerId']): r.get('pos', '') for r in csv.DictReader(open(ROOT / 'reports/ovr-inseason-2026-27/live/2026-12-01/ranking.csv', encoding='utf-8'))}

    print('\n=== Before vs After Quantitative Checks ===')
    for attr_b, attr_a in [('long', 'long_z'), ('mid', 'mid_z'), ('onBall', 'onBall_z')]:
        ps = [p for p in out['2024-25'] if p in out['2025-26'] and out['2024-25'][p].get(attr_a) is not None and out['2025-26'][p].get(attr_a) is not None and out['2024-25'][p].get('min',0)>=400 and out['2025-26'][p].get('min',0)>=400]
        rb = spearmanr([tables['2024-25'][p][attr_b] for p in ps], [tables['2025-26'][p][attr_b] for p in ps]).statistic
        ra = spearmanr([out['2024-25'][p][attr_a] for p in ps], [out['2025-26'][p][attr_a] for p in ps]).statistic
        print(f'  YoY (24->25, n={len(ps)}) {attr_b:<7}: {rb:.3f} -> {ra:.3f}')

    # Check 2025-26 onBall vs D-EPM overall & Bigs
    p_all = [p for p in out['2025-26'] if int(p) in epm25 and out['2025-26'][p].get('onBall_z') is not None and tables['2025-26'].get(p,{}).get('onBall') is not None]
    p_big = [p for p in p_all if pos_map.get(p) in ('PF', 'C')]
    p_gw = [p for p in p_all if pos_map.get(p) in ('PG', 'SG', 'SF')]
    for lbl, sub in [('All', p_all), ('Guards/Wings', p_gw), ('Bigs(PF/C)', p_big)]:
        rb = spearmanr([tables['2025-26'][p]['onBall'] for p in sub], [epm25[int(p)] for p in sub]).statistic
        ra = spearmanr([out['2025-26'][p]['onBall_z'] for p in sub], [epm25[int(p)] for p in sub]).statistic
        print(f'  25-26 onBall vs D-EPM [{lbl:<12} n={len(sub):3d}]: {rb:+.3f} -> {ra:+.3f}')


if __name__ == '__main__':
    main()
