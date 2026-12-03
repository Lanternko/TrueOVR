"""E-345：15 項單項能力值系統性量化體檢。
檢視面向：
  1. 跨季穩定度（2024-25 -> 2025-26 Spearman r，以及 E-337 clean_long_mid 對照）
  2. 2025-26 能力值 -> 下季 2026-27 即時 EPM（O / D / net）樣本外相關，與 2024-25 -> 2025-26 epm_self 樣本外相關
  3. 對應 2K27 細項評分（Three-Point Shot / Mid-Range / Close Shot / FT / Draw Foul / Pass Accuracy / Perimeter Def / Help Def IQ / Rebound）相關度
  4. 2026-12-01 實戰異常清單（高分低產量／極端低分／位置偏差案例）
"""
import csv, importlib.util, json, sys
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'reports/E227-lineup-transformer-r2'))
import e227_common as E227

_sp = importlib.util.spec_from_file_location('e269_eval', ROOT / 'reports/E269-def-coef-pooling/e269_eval.py')
X269 = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(X269)
norm_name = X269.P.norm

ATTRS_AUDIT = ['long', 'threeValue', 'mid', 'short', 'ft', 'foulDraw', 'drive', 'creation', 'pass', 'tovSkill', 'rebound', 'physique', 'onBall', 'help', 'pressure', 'gravity']

K2_SUB = {
    'long': 'Three-Point Shot',
    'threeValue': 'Three-Point Shot',
    'mid': 'Mid-Range Shot',
    'short': 'Close Shot',
    'ft': 'Free Throw',
    'foulDraw': 'Draw Foul',
    'drive': 'Layup',
    'creation': 'Ball Handle',
    'pass': 'Pass Accuracy',
    'tovSkill': 'Pass IQ',
    'rebound': 'Defensive Rebound',
    'physique': 'Strength',
    'onBall': 'Perimeter Defense',
    'help': 'Interior Defense',
    'pressure': 'Steal',
    'gravity': 'Three-Point Shot',
}


def sr(xs, ys):
    if len(xs) < 20:
        return float('nan')
    return float(spearmanr(xs, ys).statistic)


def main():
    t24 = E227.load_player_table('2024-25')
    t25 = E227.load_player_table('2025-26')

    card25 = list(csv.DictReader(open(ROOT / 'reports/card-0.3.0/ranking.csv', encoding='utf-8-sig')))
    live = list(csv.DictReader(open(ROOT / 'reports/ovr-inseason-2026-27/live/2026-12-01/ranking.csv', encoding='utf-8')))

    epm25 = {int(r['playerId']): r for r in csv.DictReader(open(ROOT / 'data/external-impact/epm_self/epm_2025-26.csv', encoding='utf-8-sig')) if float(r.get('stintPoss') or 0) >= 1000}
    epm26 = {int(r['playerId']): r for r in csv.DictReader(open(ROOT / 'reports/impact-epm-2026-27/epm-live.csv', encoding='utf-8')) if float(r.get('poss2627') or 0) >= 400}

    k2_rows = list(csv.DictReader(open(ROOT / 'reports/ovr-v55-2k27-compare/2k27_ratings.csv', encoding='utf-8')))
    k2_by_nm = {norm_name(r['name']): r for r in k2_rows}

    cur25 = json.load(open(ROOT / 'reports/E287-offdef-align-t/cur-2025-26.json', encoding='utf-8'))
    nm2pid25 = {norm_name(v['name']): int(p) for p, v in cur25.items()}
    c25_by_pid = {nm2pid25[norm_name(r['name'])]: r for r in card25 if norm_name(r['name']) in nm2pid25}

    clm = json.loads((ROOT / 'reports/E337-team-clean-long-mid/clean_long_mid.json').read_text(encoding='utf-8'))

    print('=== 1. 15 能力值多維度量化體檢表（n>=20 有效樣本） ===')
    print(f"{'Attr':<12} | {'YoY(24->25)':>11} | {'24->25EPM(O/D/N)':<18} | {'25->26EPM(O/D/N)':<18} | {'2K27 Sub':>8} | {'2K27 SubName'}")
    results = []
    for a in ATTRS_AUDIT:
        # YoY 24 -> 25
        yoy = float('nan')
        if a in E227.ATTRS:
            ps = [p for p in t24 if p in t25 and t24[p].get(a) is not None and t25[p].get(a) is not None]
            yoy = sr([t24[p][a] for p in ps], [t25[p][a] for p in ps])
        elif a == 'threeValue':
            c24_tv = clm.get('2024-25', {}); c25_tv = clm.get('2025-26', {})
            ps = [p for p in c24_tv if p in c25_tv and c24_tv[p]['min'] >= 400 and c25_tv[p]['min'] >= 400]
            yoy = sr([c24_tv[p]['tv'] for p in ps], [c25_tv[p]['tv'] for p in ps])

        # 24 -> 25 EPM
        o24 = d24 = n24 = float('nan')
        if a in E227.ATTRS:
            ps = [int(p) for p in t24 if int(p) in epm25 and t24[p].get(a) is not None]
            xs = [t24[str(p)][a] for p in ps]
            o24 = sr(xs, [float(epm25[p]['O']) for p in ps])
            d24 = sr(xs, [float(epm25[p]['D']) for p in ps])
            n24 = sr(xs, [float(epm25[p]['O']) + float(epm25[p]['D']) for p in ps])
        elif a == 'threeValue':
            c24_tv = clm.get('2024-25', {})
            ps = [int(p) for p in c24_tv if int(p) in epm25 and c24_tv[p]['min'] >= 400]
            xs = [c24_tv[str(p)]['tv'] for p in ps]
            o24 = sr(xs, [float(epm25[p]['O']) for p in ps])
            d24 = sr(xs, [float(epm25[p]['D']) for p in ps])
            n24 = sr(xs, [float(epm25[p]['O']) + float(epm25[p]['D']) for p in ps])

        # 25 -> 26 live EPM
        o25 = d25 = n25 = float('nan')
        ps25 = [p for p, r in c25_by_pid.items() if p in epm26 and float(r.get('MIN') or 0) >= 400 and r.get(a) not in (None, '')]
        if ps25:
            xs = [float(c25_by_pid[p][a]) for p in ps25]
            o25 = sr(xs, [float(epm26[p]['O']) for p in ps25])
            d25 = sr(xs, [float(epm26[p]['D']) for p in ps25])
            n25 = sr(xs, [float(epm26[p]['net']) for p in ps25])

        # 2K27 subrating
        sub_col = K2_SUB[a]
        xs_k, ys_k = [], []
        src_for_2k = card25 if a != 'gravity' else live
        for r in src_for_2k:
            if a == 'gravity':
                if int(r.get('N') or 0) < 5 or r.get('gravity') in (None, ''): continue
            else:
                if float(r.get('MIN') or 0) < 400 or r.get(a) in (None, ''): continue
            kr = k2_by_nm.get(norm_name(r['name']))
            if kr and kr.get(sub_col):
                xs_k.append(float(r[a])); ys_k.append(float(kr[sub_col]))
        r_2k = sr(xs_k, ys_k)

        s24 = f'{o24:+.2f}/{d24:+.2f}/{n24:+.2f}' if not np.isnan(o24) else '      n/a       '
        s25 = f'{o25:+.2f}/{d25:+.2f}/{n25:+.2f}' if not np.isnan(o25) else '      n/a       '
        print(f"{a:<12} | {yoy:11.3f} | {s24:<18} | {s25:<18} | {r_2k:8.3f} | {sub_col}")
        results.append((a, yoy, o24, d24, n24, o25, d25, n25, r_2k))

    # 2. Concrete outlier check on 2026-12-01 live N>=10 players
    print('\n=== 2. 2026-12-01 本季 N>=8 實戰最大偏差案例抽查 ===')
    live_act = [r for r in live if int(r.get('N') or 0) >= 8 and float(r.get('MIN26') or 0) >= 180]
    # Check 3PT: long vs threeValue discrepancy
    diffs_3 = sorted([(float(r['threeValue']) - float(r['long']), r['name'], float(r['long']), float(r['threeValue']), int(r['fg3m26']), int(r['fg3a26']), float(r['ovr']))
                      for r in live_act if r.get('threeValue') not in (None, '') and r.get('long') not in (None, '')],
                     key=lambda x: -abs(x[0]))
    print('Top 10 |threeValue - long| discrepancies:')
    for df, nm, lg, tv, m3, a3, ovr in diffs_3[:10]:
        print(f"  {nm:<22} long={lg:5.1f} threeVal={tv:5.1f} (diff={df:+5.1f}) 3P={m3}/{a3} OVR={ovr:.1f}")

    # Check top 8 mid vs OVR / TS
    mids = sorted([(float(r['mid']), r['name'], float(r['ovr']), int(r['N']), float(r['MIN26'])) for r in live_act if r.get('mid') not in (None, '')], key=lambda x: -x[0])
    print('Top 10 mid in 2026-12-01 (N>=8):', [(x[1], round(x[0],1), x[2]) for x in mids[:10]])

    # Check top/bottom onBall for stars/bigs
    obs = sorted([(float(r['onBall']), r['name'], r['pos'], float(r['ovr'])) for r in live_act if r.get('onBall') not in (None, '')], key=lambda x: -x[0])
    print('Top 10 onBall (N>=8):', [(x[1], x[2], round(x[0],1), x[3]) for x in obs[:10]])
    print('Bottom 8 onBall among Top-35 OVR:', [(r['name'], r['pos'], float(r['onBall']), float(r['ovr'])) for r in live[:35] if r.get('onBall') not in (None,'') and float(r['onBall']) < 55])

    # Check attribute vs OVR mismatch (mean of offensive attrs vs off)
    print('\n=== 3. 2026-12-01 E337-4FAM 與 網站顯示各欄對照確認 ===')
    print('Card OVR uses 15 ATTRS linear pred0 + mixBonus + formBonus -> 40% weight in DEC40.')
    print('E337-4FAM team & T-swap uses ATTRS (with long=threeValue & mid shrunk k=400) + 26 tracking stats + 3 age cols (15% in DEC40).')
    print('E-335/E-344 neural net uses boxscore L=40 sequence + season stats + EPM (45% in DEC40), NOT the 15 single attrs.')


if __name__ == '__main__':
    main()
