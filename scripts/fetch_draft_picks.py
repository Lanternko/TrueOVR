"""收集 30 支 NBA 球隊未來選秀權（2027–2033 首輪＋2027 次輪）→ data/season-source-2026-27/draft-picks.json。

資料來源：
1. 2027 首輪／次輪：即時抓取 Tankathon (https://www.tankathon.com/full_draft) 的 60 順位歸屬與來源隊。
2. 2028–2033 首輪：依 NBA 七年規則（Seven-Year Rule）每隊預設擁有自有首輪，再套用已交易／互換／保護帳本
   （整理自 RealGM／HoopsRumors／NBA 官方交易紀錄，含 2026-12-11 BKN↔NOP 交易）。

用法：python -I -X utf8 scripts/fetch_draft_picks.py [--offline]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / 'data/season-source-2026-27/draft-picks.json'

TEAMS = [
    'ATL', 'BOS', 'BKN', 'CHA', 'CHI', 'CLE', 'DAL', 'DEN', 'DET', 'GSW',
    'HOU', 'IND', 'LAC', 'LAL', 'MEM', 'MIA', 'MIL', 'MIN', 'NOP', 'NYK',
    'OKC', 'ORL', 'PHI', 'PHX', 'POR', 'SAC', 'SAS', 'TOR', 'UTA', 'WAS',
]

# Tankathon 隊名 / logo 代碼 → 本站標準三字母代碼
TANK_MAP = {
    'Atlanta': 'ATL', 'Boston': 'BOS', 'Brooklyn': 'BKN', 'Charlotte': 'CHA',
    'Chicago': 'CHI', 'Cleveland': 'CLE', 'Dallas': 'DAL', 'Denver': 'DEN',
    'Detroit': 'DET', 'Golden State': 'GSW', 'Houston': 'HOU', 'Indiana': 'IND',
    'LA Clippers': 'LAC', 'Los Angeles Clippers': 'LAC', 'LA Lakers': 'LAL',
    'Los Angeles Lakers': 'LAL', 'Memphis': 'MEM', 'Miami': 'MIA',
    'Milwaukee': 'MIL', 'Minnesota': 'MIN', 'New Orleans': 'NOP',
    'New York': 'NYK', 'Oklahoma City': 'OKC', 'Orlando': 'ORL',
    'Philadelphia': 'PHI', 'Phoenix': 'PHX', 'Portland': 'POR',
    'Sacramento': 'SAC', 'San Antonio': 'SAS', 'Toronto': 'TOR',
    'Utah': 'UTA', 'Washington': 'WAS',
}

# 2028–2033 已交易／互換首輪帳本（owner: 實際擁有隊, orig: 原始所屬隊, year, prot: 保護/互換說明, swap: 是否為互換權而非額外籤）
# 若某隊的 orig 首輪被交易出去，預設從原隊移除並轉交 owner；若 swap=True 則表示 owner 保留 1 支首輪（取兩隊較佳）。
FUTURE_MOVED_FIRSTS = [
    # ---- 2028 ----
    {'year': 2028, 'orig': 'BKN', 'owner': 'PHI', 'prot': 'Top-8 保護 (via BKN)'},
    {'year': 2028, 'orig': 'LAC', 'owner': 'PHI', 'prot': '無保護 (via LAC)'},
    {'year': 2028, 'orig': 'MIL', 'owner': 'POR', 'prot': '與 MIL/POR 互換權 (Swap)', 'swap': True},
    {'year': 2028, 'orig': 'BOS', 'owner': 'SAS', 'prot': 'Top-1 保護互換權 (Swap)', 'swap': True},
    {'year': 2028, 'orig': 'DAL', 'owner': 'OKC', 'prot': '與 OKC 互換權 (Swap)', 'swap': True},
    {'year': 2028, 'orig': 'PHX', 'owner': 'BKN', 'prot': '與 BKN/WAS/PHI 互換權 (Swap)', 'swap': True},
    {'year': 2028, 'orig': 'CLE', 'owner': 'UTA', 'prot': '與 UTA/ATL 互換權 (Swap)', 'swap': True},
    {'year': 2028, 'orig': 'ORL', 'owner': 'MEM', 'prot': '無保護 (via ORL)'},
    {'year': 2028, 'orig': 'DEN', 'owner': 'OKC', 'prot': 'Top-5 保護 (via DEN)'},
    # ---- 2029 ----
    {'year': 2029, 'orig': 'NYK', 'owner': 'BKN', 'prot': '無保護 (via NYK)'},
    {'year': 2029, 'orig': 'DAL', 'owner': 'HOU', 'prot': 'HOU/PHX/DAL 前二順位 (via DAL)'},
    {'year': 2029, 'orig': 'PHX', 'owner': 'NOP', 'prot': 'HOU/PHX/DAL 最差順位 (2026-12-11 BKN↔NOP)'},
    {'year': 2029, 'orig': 'MIL', 'owner': 'POR', 'prot': '無保護 (via MIL)'},
    {'year': 2029, 'orig': 'CLE', 'owner': 'UTA', 'prot': '無保護 (via CLE)'},
    {'year': 2029, 'orig': 'MIN', 'owner': 'UTA', 'prot': 'Top-5 保護 (via MIN)'},
    {'year': 2029, 'orig': 'LAL', 'owner': 'DAL', 'prot': '無保護 (via LAL)'},
    {'year': 2029, 'orig': 'DEN', 'owner': 'OKC', 'prot': 'Top-5 保護 (via DEN)'},
    {'year': 2029, 'orig': 'LAC', 'owner': 'PHI', 'prot': 'Top-3 保護互換權 (Swap)', 'swap': True},
    {'year': 2029, 'orig': 'WAS', 'owner': 'POR', 'prot': 'POR/BOS/MIL 次佳順位 (via BOS/MIL)', 'swap': True},
    # ---- 2030 ----
    {'year': 2030, 'orig': 'DAL', 'owner': 'SAS', 'prot': '與 SAS 互換權 (Swap)', 'swap': True},
    {'year': 2030, 'orig': 'MIL', 'owner': 'POR', 'prot': '與 POR 互換權 (Swap)', 'swap': True},
    {'year': 2030, 'orig': 'PHX', 'owner': 'MEM', 'prot': '與 WAS/MEM 互換權 (Swap)', 'swap': True},
    {'year': 2030, 'orig': 'MIN', 'owner': 'SAS', 'prot': 'Top-1 保護互換權 (Swap)', 'swap': True},
    {'year': 2030, 'orig': 'GSW', 'owner': 'WAS', 'prot': 'Top-20 保護 (via GSW)'},
    {'year': 2030, 'orig': 'ORL', 'owner': 'MEM', 'prot': '無保護 (via ORL)'},
    # ---- 2031 ----
    {'year': 2031, 'orig': 'NYK', 'owner': 'BKN', 'prot': '無保護 (via NYK)'},
    {'year': 2031, 'orig': 'MIN', 'owner': 'SAS', 'prot': '無保護 (via MIN)'},
    {'year': 2031, 'orig': 'PHX', 'owner': 'UTA', 'prot': '無保護 (via PHX)'},
    {'year': 2031, 'orig': 'SAC', 'owner': 'SAS', 'prot': '與 SAS 互換權 (Swap)', 'swap': True},
    {'year': 2031, 'orig': 'DEN', 'owner': 'OKC', 'prot': 'Top-5 保護 (via DEN)'},
    {'year': 2031, 'orig': 'MIL', 'owner': 'NOP', 'prot': '無保護 (via MIL)'},
    # 2026 夏 Peyton Watson 先簽後換：CLE 2031 首輪 → DEN；2026-12-16 DEN↔LAC（Gordon 交易）再轉給 LAC。
    # 名單資料還沒把 Gordon 移到 LAC 前先留在 DEN，名單更新後 owner 改 'LAC'。
    {'year': 2031, 'orig': 'CLE', 'owner': 'DEN', 'prot': '無保護 (via CLE)'},
    # ---- 2032 ----
    {'year': 2032, 'orig': 'NYK', 'owner': 'BKN', 'prot': '互換權 (Swap)', 'swap': True},
    {'year': 2032, 'orig': 'DEN', 'owner': 'BKN', 'prot': '無保護 (via DEN)'},
]

# 2028–2033 已交易次輪帳本（依七年規則其餘預設為各隊自有次輪）
FUTURE_MOVED_SECONDS = [
    {'year': 2028, 'orig': 'BKN', 'owner': 'NOP', 'projPick': 40, 'prot': 'via BKN (2026-12-11 BKN↔NOP)'},
    # 同上 Watson 交易：SAC 2032 次輪（原由 CLE 持有）→ DEN；Gordon 交易後轉 LAC（名單更新後 owner 改 'LAC'）
    {'year': 2032, 'orig': 'SAC', 'owner': 'DEN', 'prot': 'via SAC'},
]

# 2026-12-11 BKN↔NOP 交易的 2027 首輪覆寫（若 Tankathon 尚未反映時補齊）
RECENT_2027_OVERRIDES = [
    # NYK 2027 首輪：原 BKN 持有 → 2026-12-11 交易至 NOP（Top-16 保護）
    {'orig': 'NYK', 'owner': 'NOP', 'prot': 'Top-16 保護 (2026-12-11 BKN↔NOP)'},
]


def fetch_tankathon_2027() -> tuple[list[dict], list[dict]]:
    """抓 Tankathon full_draft 的 2027 首輪 (1-30) 與次輪 (31-60)。"""
    url = 'https://www.tankathon.com/full_draft'
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    })
    html = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', errors='replace')
    parts = html.split('2nd Round')
    if len(parts) < 2:
        raise RuntimeError('Tankathon HTML 結構改變：找不到 2nd Round')

    def parse_round(chunk: str, rnd: int) -> list[dict]:
        out = []
        for row in re.findall(r'<tr>(.*?)</tr>', chunk, re.S):
            m_num = re.search(r'pick-num">(\d+)<', row)
            m_owner = re.search(r'<div class="desktop">([^<]+)</div>', row)
            if not (m_num and m_owner):
                continue
            num = int(m_num.group(1))
            owner = TANK_MAP.get(m_owner.group(1).strip())
            m_orig = re.search(r'alt="From ([^"]+)"', row)
            orig = TANK_MAP.get(m_orig.group(1).strip()) if m_orig else owner
            if not owner:
                continue
            out.append({
                'year': 2027,
                'round': rnd,
                'projPick': num,
                'owner': owner,
                'orig': orig or owner,
                'prot': f'via {orig}' if orig and orig != owner else '自有',
                'swap': False,
            })
        return out

    r1 = parse_round(parts[0], 1)
    r2 = parse_round(parts[1], 2)
    if len(r1) < 25:
        raise RuntimeError(f'Tankathon 首輪只抓到 {len(r1)} 支')
    return r1, r2


def build_draft_picks(offline: bool = False) -> dict:
    r1_2027, r2_2027 = [], []
    source = 'tankathon+ledger'
    if not offline:
        try:
            r1_2027, r2_2027 = fetch_tankathon_2027()
        except Exception as e:
            print(f'[warn] Tankathon 抓取失敗 ({e})，改用快取或預設', file=sys.stderr)
            source = 'fallback-ledger'

    if not r1_2027 and OUT_PATH.exists():
        old = json.loads(OUT_PATH.read_text(encoding='utf-8'))
        for abbr, tdata in (old.get('teams') or {}).items():
            for p in tdata.get('firsts') or []:
                if p.get('year') == 2027:
                    r1_2027.append({**p, 'owner': abbr})
            for p in tdata.get('seconds') or []:
                if p.get('year') == 2027:
                    r2_2027.append({**p, 'owner': abbr})

    if not r1_2027:
        # 最差回退：每隊自有 2027 首輪
        r1_2027 = [{'year': 2027, 'round': 1, 'projPick': i + 1, 'owner': t, 'orig': t, 'prot': '自有', 'swap': False}
                   for i, t in enumerate(TEAMS)]

    # 套用 2026-12-11 最新交易覆寫（若 Tankathon 尚未反映）
    for ov in RECENT_2027_OVERRIDES:
        for p in r1_2027:
            if p['orig'] == ov['orig']:
                p['owner'] = ov['owner']
                p['prot'] = ov['prot']

    by_team: dict[str, dict] = {t: {'firsts': [], 'seconds': []} for t in TEAMS}

    # 放入 2027 首輪 & 次輪
    for p in r1_2027:
        by_team[p['owner']]['firsts'].append({
            'id': f"2027-R1-{p['orig']}",
            'year': 2027,
            'round': 1,
            'orig': p['orig'],
            'projPick': p['projPick'],
            'prot': p['prot'],
            'swap': bool(p.get('swap', False)),
        })
    for p in r2_2027:
        by_team[p['owner']]['seconds'].append({
            'id': f"2027-R2-{p['orig']}",
            'year': 2027,
            'round': 2,
            'orig': p['orig'],
            'projPick': p['projPick'],
            'prot': p['prot'],
            'swap': False,
        })

    # 2028–2033 首輪：先每隊預設自有，再套用 FUTURE_MOVED_FIRSTS
    moved_outright = {(m['year'], m['orig']): m for m in FUTURE_MOVED_FIRSTS if not m.get('swap')}
    swaps_by_owner: dict[tuple[int, str], list[dict]] = {}
    for m in FUTURE_MOVED_FIRSTS:
        if m.get('swap'):
            swaps_by_owner.setdefault((m['year'], m['owner']), []).append(m)

    for year in range(2028, 2034):
        for t in TEAMS:
            if (year, t) in moved_outright:
                m = moved_outright[(year, t)]
                by_team[m['owner']]['firsts'].append({
                    'id': f"{year}-R1-{t}",
                    'year': year,
                    'round': 1,
                    'orig': t,
                    'projPick': None,
                    'prot': m['prot'],
                    'swap': False,
                })
            else:
                sw = swaps_by_owner.get((year, t))
                prot = sw[0]['prot'] if sw else '自有'
                orig = sw[0]['orig'] if sw else t
                by_team[t]['firsts'].append({
                    'id': f"{year}-R1-{t}",
                    'year': year,
                    'round': 1,
                    'orig': orig,
                    'projPick': None,
                    'prot': prot,
                    'swap': bool(sw),
                })

    # 2028–2033 次輪：依七年規則預設每隊每年自有 1 支，再套用 FUTURE_MOVED_SECONDS
    moved_r2 = {(m['year'], m['orig']): m for m in FUTURE_MOVED_SECONDS}
    for year in range(2028, 2034):
        for t in TEAMS:
            if (year, t) in moved_r2:
                m = moved_r2[(year, t)]
                by_team[m['owner']]['seconds'].append({
                    'id': f"{year}-R2-{t}",
                    'year': year,
                    'round': 2,
                    'orig': t,
                    'projPick': m.get('projPick'),
                    'prot': m['prot'],
                    'swap': False,
                })
            else:
                by_team[t]['seconds'].append({
                    'id': f"{year}-R2-{t}",
                    'year': year,
                    'round': 2,
                    'orig': t,
                    'projPick': None,
                    'prot': '自有',
                    'swap': False,
                })

    # 排序並標記 Stepien Rule 可交易性
    for t in TEAMS:
        by_team[t]['firsts'].sort(key=lambda x: (x['year'], x.get('projPick') or 99, x['orig']))
        by_team[t]['seconds'].sort(key=lambda x: (x['year'], x.get('projPick') or 99, x['orig']))
        # 計算每年有幾支首輪
        yr_cnt: dict[int, int] = {}
        for p in by_team[t]['firsts']:
            yr_cnt[p['year']] = yr_cnt.get(p['year'], 0) + 1
        # Stepien Rule 簡易預估可交易首輪數：該年有 >=2 支必可多出 1 支；否則隔年可出
        by_team[t]['firstCount'] = len(by_team[t]['firsts'])
        by_team[t]['secondCount'] = len(by_team[t]['seconds'])

    return {
        'generatedAt': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
        'source': source,
        'years': list(range(2027, 2034)),
        'teams': by_team,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--offline', action='store_true')
    args = ap.parse_args(argv)
    doc = build_draft_picks(offline=args.offline)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    counts = sorted([(t, d['firstCount']) for t, d in doc['teams'].items()], key=lambda x: -x[1])
    print(f'Wrote {OUT_PATH} ({doc["source"]})')
    print('Top 10 FRP teams:', counts[:10])
    print('Bottom 5 FRP teams:', counts[-5:])
    return 0


if __name__ == '__main__':
    sys.exit(main())
