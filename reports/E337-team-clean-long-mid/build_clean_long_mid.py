"""E-337 建置 2021-22～2025-26 各季嚴格因果的 clean `threeValue`（產量 × 收縮三分命中率超額）與 `min_season`（供 mid 小樣本收縮）。"""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'clean_long_mid.json'
SEASONS = [
    ('2021-22', ROOT / 'data/defense-seventh/2021-22/player-games.json'),
    ('2022-23', ROOT / 'data/defense-seventh/2022-23/player-games.json'),
    ('2023-24', ROOT / 'data/defense-seventh/2023-24/player-games.json'),
    ('2024-25', ROOT / 'data/defense-seventh/2024-25/player-games.json'),
    ('2025-26', ROOT / 'data/season-source/player-games.json'),
]


def parse_min(v):
    if v is None or v == '': return 0.0
    if isinstance(v, (int, float)): return float(v)
    if ':' in v: a, b = v.split(':'); return int(a) + int(b) / 60.0
    return float(v)


def main():
    out = {}
    for s, fp in SEASONS:
        d = json.load(open(fp, encoding='utf-8'))
        d = d.get('data', d)
        rs = d['resultSets'][0] if isinstance(d['resultSets'], list) else d['resultSets']
        H = rs['headers']
        i_p, i_m, i_3m, i_3a = H.index('PLAYER_ID'), H.index('MIN'), H.index('FG3M'), H.index('FG3A')
        acc = defaultdict(lambda: [0.0, 0.0, 0.0])  # min, 3m, 3a
        for r in rs['rowSet']:
            mn = parse_min(r[i_m])
            if mn <= 0: continue
            a = acc[str(int(r[i_p]))]
            a[0] += mn; a[1] += float(r[i_3m] or 0); a[2] += float(r[i_3a] or 0)
        tot_3m = sum(v[1] for v in acc.values()); tot_3a = sum(v[2] for v in acc.values())
        lg_3p = tot_3m / max(1.0, tot_3a)
        rep_3p = lg_3p - 0.035
        k3 = 120.0
        s_out = {}
        for pid, (mn, m3, a3) in acc.items():
            if mn < 10.0: continue
            p3_shr = (m3 + k3 * lg_3p) / (a3 + k3)
            tv = (a3 / mn * 36.0) * (p3_shr - rep_3p)
            s_out[pid] = {'tv': round(tv, 4), 'min': round(mn, 1), 'fg3a36': round(a3 / mn * 36.0, 3), 'fg3p_shr': round(p3_shr, 4)}
        out[s] = s_out
        print(f'{s}: n={len(s_out)}, lg_3p={lg_3p:.4f}')
    OUT.write_text(json.dumps(out), encoding='utf-8')
    print('Saved', OUT)


if __name__ == '__main__':
    main()
