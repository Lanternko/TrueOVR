"""建置交易價值與交易模擬分頁資料 → trade-data.json。

輸入：
  - <live_dir>/ranking.csv（最新賽中球員 OVR 與各項能力值）
  - data/season-source-2026-27/team-ratings.json（30 隊戰績、ORTG/DRTG/NET、預測勝場、輪替分鐘）
  - reports/salary-corr/source/bref.html（2026-27 至 2031-32 球員合約與薪資）
  - data/defense-seventh/2026-27/birthdates.json（球員生日 → 開季年齡）
  - data/season-source-2026-27/draft-picks.json（30 隊 2027–2033 選秀權）

用法：python -I -X utf8 scripts/build_trade_data.py <out.json> [live_dir]
"""
from __future__ import annotations

import csv
import datetime as dt
import html as html_lib
import json
import math
import re
import statistics
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import season_nav as sn  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LIVE_ROOT = ROOT / 'reports/ovr-inseason-2026-27/live'
RATINGS_PATH = ROOT / 'data/season-source-2026-27/team-ratings.json'
BREF_PATH = ROOT / 'reports/salary-corr/source/bref.html'
BIRTHDATES_PATH = ROOT / 'data/defense-seventh/2026-27/birthdates.json'
PICKS_PATH = ROOT / 'data/season-source-2026-27/draft-picks.json'

# 固定 240 分鐘 10 人輪替槽位權重（先發 5 人 + 主要替補 5 人，消除變動分母造成的辛普森悖論）
ROT_WEIGHTS = [34, 32, 30, 28, 26, 22, 20, 18, 16, 14]

# 2026-27 NBA CBA 薪資門檻（美元）
CBA_2026_27 = {
    'season': '2026-27',
    'cap': 164_961_000,
    'tax': 200_428_000,
    'apron1': 209_015_000,
    'apron2': 221_686_000,
    'minRoster': 14,
    'maxRoster': 15,
    'minSalaryEst': 2_100_000,
}

# BBRef 常見姓名別名（ranking.csv -> bref.html）
NAME_ALIASES = {
    'ronald holland': 'ron holland',
    'carlton carrington': 'bub carrington',
    'nicolas claxton': 'nic claxton',
    'herbert jones': 'herb jones',
    'alexander sarr': 'alex sarr',
    'gg jackson': 'gregory jackson',
    'cameron thomas': 'cam thomas',
    'cameron johnson': 'cam johnson',
    'robert williams': 'robert williams',
    'kj martin': 'kenyon martin',
    'bones hyland': 'nahshon hyland',
    'trey murphy': 'trey murphy',
    'michael porter': 'michael porter',
    'pj washington': 'p j washington',
    'aj green': 'a j green',
    'oj anunoby': 'og anunoby',
}

# 球隊中文名（與戰力排行一致）
TEAM_ZH = {
    'ATL': '老鷹', 'BOS': '塞爾提克', 'BKN': '籃網', 'CHA': '黃蜂', 'CHI': '公牛',
    'CLE': '騎士', 'DAL': '獨行俠', 'DEN': '金塊', 'DET': '活塞', 'GSW': '勇士',
    'HOU': '火箭', 'IND': '溜馬', 'LAC': '快艇', 'LAL': '湖人', 'MEM': '灰熊',
    'MIA': '熱火', 'MIL': '公鹿', 'MIN': '灰狼', 'NOP': '鵜鶘', 'NYK': '尼克',
    'OKC': '雷霆', 'ORL': '魔術', 'PHI': '76人', 'PHX': '太陽', 'POR': '拓荒者',
    'SAC': '國王', 'SAS': '馬刺', 'TOR': '暴龍', 'UTA': '爵士', 'WAS': '巫師',
}

# 球隊屬性定義（與 lite_cells.py 對齊）
TEAM_ATTR_META = [
    ('outside', '外線', '三分＋中距＋罰球'),
    ('inside', '內線', '近框＋製造犯規'),
    ('handle', '持球', '自主創造＋擋拆'),
    ('play', '組織', '傳球＋少失誤'),
    ('perim', '外防', '單防＋壓迫'),
    ('rim', '護框', '協防與護框'),
    ('reb', '籃板', '籃板能力'),
]


def _norm_name(s: str) -> str:
    s = unicodedata.normalize('NFKD', html_lib.unescape(s or '')).encode('ascii', 'ignore').decode('ascii').lower()
    s = re.sub(r'[^a-z0-9 ]', ' ', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def _parse_money(s: str) -> int:
    digits = re.sub(r'[^0-9]', '', s or '')
    return int(digits) if digits else 0


def _latest_live_dir() -> Path:
    state = LIVE_ROOT / 'publish_state.json'
    if state.exists():
        cutoff = json.loads(state.read_text(encoding='utf-8')).get('dataCutoff')
        if cutoff and (LIVE_ROOT / cutoff / 'ranking.csv').exists():
            return LIVE_ROOT / cutoff
    dates = sorted([p for p in LIVE_ROOT.iterdir() if p.is_dir() and re.fullmatch(r'\d{4}-\d{2}-\d{2}', p.name)])
    if not dates:
        raise RuntimeError(f'找不到 live 資料夾：{LIVE_ROOT}')
    return dates[-1]


def load_salaries() -> dict[str, dict]:
    """解析 reports/salary-corr/source/bref.html → {norm_name: {sal, yrs, future, gtd, team}}。"""
    if not BREF_PATH.exists():
        return {}
    text = BREF_PATH.read_text(encoding='utf-8', errors='replace')
    out: dict[str, dict] = {}
    for tr in re.findall(r'<tr[^>]*><th[^>]*data-stat="ranker"[^>]*>\d+</th>(.*?)</tr>', text):
        cells = {k: re.sub(r'<[^>]+>', '', v).strip()
                 for k, v in re.findall(r'data-stat="([^"]+)"[^>]*>(.*?)</td>', tr)}
        raw_name = html_lib.unescape(cells.get('player', ''))
        if not raw_name:
            continue
        ys = [_parse_money(cells.get(f'y{i}', '')) for i in range(1, 7)]
        y1 = ys[0]
        if y1 <= 0:
            continue
        yrs = sum(1 for v in ys if v > 0)
        gtd = _parse_money(cells.get('remain_gtd', '')) or sum(ys)
        rec = {
            'sal': y1,
            'yrs': yrs,
            'future': [v for v in ys if v > 0],
            'gtd': gtd,
            'brefTeam': cells.get('team_id', ''),
        }
        k = _norm_name(raw_name)
        # 若同人出現多次（被裁重簽），保留 2026-27 薪水較高的主合約
        if k not in out or rec['sal'] > out[k]['sal']:
            out[k] = rec
    return out


def load_ages() -> dict[str, float]:
    """由 birthdates.json 計算截至 2026-10-20 開季的年齡。"""
    if not BIRTHDATES_PATH.exists():
        return {}
    doc = json.loads(BIRTHDATES_PATH.read_text(encoding='utf-8'))
    bmap = doc.get('birthdates') or doc.get('data') or {}
    if not isinstance(bmap, dict):
        return {}
    ref = dt.date(2026, 10, 20)
    out = {}
    for pid, ds in bmap.items():
        if not isinstance(ds, str) or len(ds) < 10:
            continue
        try:
            b = dt.date.fromisoformat(ds[:10])
            out[str(pid)] = round((ref - b).days / 365.25, 1)
        except ValueError:
            continue
    return out


def pos_group(pos: str) -> str:
    """位置分群：G (PG/SG) / W (SG/SF/PF 側翼) / B (PF/C 內線)。"""
    p = (pos or '').upper().strip()
    if p == 'PG':
        return 'G'
    if p in ('SG', 'SF'):
        return 'W'
    if p == 'PF':
        return 'W'
    if p == 'C':
        return 'B'
    return 'W'


def fair_salary_m(ovr: float) -> float:
    """依據 OVR 估算 2026-27 NBA（薪資上限 $165M）市場合理年薪（百萬美元）。
    OVR 60 ≈ $4.4M（替補底薪以上）
    OVR 70 ≈ $15.5M（全額中產）
    OVR 78 ≈ $28.8M（優質先發）
    OVR 85 ≈ $43.1M（25% 頂薪／準全明星）
    OVR 92 ≈ $59.1M（35% 頂薪）
    OVR 98+ ≈ $72.0M（超級頂薪市場價值）
    """
    x = max(0.0, ovr - 55.0)
    return round(min(72.0, 2.2 + 0.165 * (x ** 1.62)), 2)


def calc_player_trade_value(ovr: float, age: float, sal_m: float, yrs: int, mpg: float, future_m: list[float] | None = None) -> dict:
    """計算球員交易價值（TV），回傳拆解：{tv, talent, ageAdj, contractAdj, fairSalM}。

    設計原則：
    - 量尺與選秀權對齊：#1 ≈ 68 TV，#5 ≈ 43，#10 ≈ 24，#20 ≈ 9.5，#30 ≈ 5.2；優質先發 ≈ 35–48，全明星 ≈ 60–95，年輕超巨 ≈ 120–190。
    - 實力分（talent）：OVR 58 以下趨近 0，非線性凸函數反映 NBA 明星溢價。
    - 年齡係數（ageAdj）：以 26.5 歲為基準；年輕核心（20-24）享有成長溢價，30+ 歲逐年折價。
    - 合約盈餘（contractAdj）：逐年以 (市場合理年薪 - 該年實際薪資) 折現（最多算未來 4 季，折現因子 0.85/0.75/0.65/0.55）；
      - 1 年到期負盈餘折減極輕（0.08，清空間／配薪工具不是多年毒藥），多年溢價約才是真負資產（0.45）；
      - 1 年到期即戰力主力套用租借／續約風險折價，且隨 32+ 歲平滑衰減（避免與高齡折價雙重重罰）。
    """
    # 1. 實力底值（非線性凸函數，反映 NBA 明星溢價）
    above = max(0.0, ovr - 58.0)
    talent = 0.56 * (above ** 1.42)
    if ovr < 58.0:
        talent = (ovr - 58.0) * 0.35

    # 2. 年齡成長／衰退調整
    if age <= 26.5:
        age_mult = 1.0 + min(0.32, (26.5 - age) * 0.048)
    else:
        age_mult = max(0.45, 1.0 - (age - 26.5) * 0.045)
    age_adj = talent * (age_mult - 1.0)
    if age <= 23.0 and ovr >= 58.0:
        age_adj += (23.5 - age) * 0.9

    # 3. 逐年合約盈餘（Contract Surplus）
    fair = fair_salary_m(ovr)
    sched = future_m[:4] if future_m else [sal_m] * min(4, max(1, yrs))
    yr_weights = [0.85, 0.75, 0.65, 0.55]
    contract_adj = 0.0
    for idx, ysal in enumerate(sched):
        w = yr_weights[idx]
        # 預估薪資上限每年漲 6%，市場合理薪資跟著微漲
        fair_yr = fair * (1.06 ** idx)
        surplus = fair_yr - ysal
        if surplus >= 0:
            pos_rate = 0.22 if ovr < 70.0 else 0.34
            contract_adj += surplus * w * pos_rate
        else:
            neg_rate = 0.08 if len(sched) <= 1 else 0.45
            contract_adj += surplus * w * neg_rate

    # 控制權調整：即戰力球員只剩 1 年到期約時，有離隊或被迫頂薪續約的租借風險；
    # 32+ 歲老將已套用高齡折價且短約反避開養老毒約，故租借折價隨年齡衰減
    base_val = talent + age_adj
    age_rent_scale = max(0.25, min(1.0, (36.5 - age) / 7.5))
    if yrs <= 1 and base_val >= 10.0:
        contract_adj -= (base_val - 6.0) * 0.36 * age_rent_scale
    elif yrs == 2 and base_val >= 20.0:
        contract_adj -= (base_val - 16.0) * 0.06 * age_rent_scale

    tv = talent + age_adj + contract_adj
    return {
        'tv': round(tv, 1),
        'talent': round(talent, 1),
        'ageAdj': round(age_adj, 1),
        'contractAdj': round(contract_adj, 1),
        'fairSalM': fair,
    }


def pick_slot_value(slot: float, rnd: int = 1) -> float:
    """依選秀順位（1-60）回傳選秀權基礎交易價值（與球員 TV 同量尺）。
    首輪：#1 ≈ 68, #3 ≈ 54, #5 ≈ 43, #10 ≈ 24, #15 ≈ 15, #20 ≈ 9.5, #25 ≈ 6.7, #30 ≈ 5.2
    次輪：#31 ≈ 4.0, #35 ≈ 3.2, #40 ≈ 2.5, #45 ≈ 1.9, #52 ≈ 1.3, #60 ≈ 0.9
    """
    if rnd == 2 or slot > 30:
        s2 = max(31.0, min(60.0, slot))
        return round(max(0.8, 4.0 * math.exp(-0.052 * (s2 - 31.0))), 1)
    s1 = max(1.0, min(30.0, slot))
    val = 3.5 + 64.5 * math.exp(-0.125 * (s1 - 1.0))
    return round(val, 1)


# NBA 樂透抽籤（2019 起）：14 支樂透隊依戰績順位持有的組合數（共 1000），抽前 4 順位，其餘依戰績遞補
_LOTTERY_COMBOS = (140, 140, 140, 125, 105, 90, 75, 60, 45, 30, 20, 15, 10, 5)


def _lottery_slot_dist() -> list[list[float]]:
    """回傳 dist[seed][slot]：戰績第 seed+1 差的球隊最後落在第 slot+1 順位的機率（精確列舉前 4 抽）。"""
    n = len(_LOTTERY_COMBOS)
    dist = [[0.0] * n for _ in range(n)]

    def rec(drawn: tuple, prob: float):
        if len(drawn) == 4:
            for slot, s in enumerate(drawn):
                dist[s][slot] += prob
            rest = [s for s in range(n) if s not in drawn]
            for k, s in enumerate(rest):
                dist[s][4 + k] += prob
            return
        left = sum(_LOTTERY_COMBOS[s] for s in range(n) if s not in drawn)
        for s in range(n):
            if s not in drawn:
                rec(drawn + (s,), prob * _LOTTERY_COMBOS[s] / left)

    rec((), 1.0)
    return dist


_LOTTERY_DIST = _lottery_slot_dist()


def lottery_ev_value(proj: float) -> float:
    """樂透區首輪籤（預估順位 ≤14）的期望交易價值：依抽籤機率平均各順位價值，非整數順位線性內插。
    例：戰績最差（預估 #1）只有 14% 抽到狀元、47.9% 落到 #5，期望價值 ≈ 51，不是狀元籤的 68。"""
    def seed_ev(seed: int) -> float:
        row = _LOTTERY_DIST[seed - 1]
        return sum(p * pick_slot_value(slot + 1, rnd=1) for slot, p in enumerate(row))

    proj = max(1.0, min(14.0, proj))
    lo = int(math.floor(proj))
    hi = min(14, lo + 1)
    frac = proj - lo
    return seed_ev(lo) * (1.0 - frac) + seed_ev(hi) * frac


def value_draft_pick(pick: dict, team_pred_rank: dict[str, float]) -> dict:
    """估算單支選秀權的期望順位與交易價值（考慮年份折現、均值回歸、保護與互換權）。"""
    year = int(pick['year'])
    rnd = int(pick.get('round', 1))
    orig = pick.get('orig', '')
    prot = pick.get('prot', '')
    is_swap = bool(pick.get('swap', False))
    years_out = max(0, year - 2027)

    # 期望順位：2027 直接用 Tankathon 即時順位；2028+ 用原始隊戰力排名向 #15 均值回歸
    if pick.get('projPick'):
        proj = float(pick['projPick'])
    else:
        # 球隊越強順位越後面（#1 最弱 ~ #30 最強）
        cur_slot = team_pred_rank.get(orig, 15.5)
        reg = min(0.75, 0.25 + 0.13 * years_out)
        base_slot = cur_slot * (1.0 - reg) + 15.5 * reg
        proj = round(30.0 + base_slot if rnd == 2 else base_slot, 1)

    if rnd == 2:
        base = pick_slot_value(proj if proj > 30 else 45.0, rnd=2)
    elif proj <= 14.0:
        # 樂透區：順位要抽籤，不能把「預估第 1」當成保證狀元
        base = lottery_ev_value(proj)
    elif proj < 15.0:
        # 14～15 之間在樂透期望值與第 15 順位之間線性內插，避免 14→14.5 價值斷崖
        f = proj - 14.0
        base = lottery_ev_value(14.0) * (1.0 - f) + pick_slot_value(15.0, rnd=1) * f
    else:
        base = pick_slot_value(proj, rnd=1)

    # 時間折現（每年折現 4%）
    disc = (0.96 ** years_out)
    val = base * disc

    # 保護條件與最差順位調整
    p_low = prot.lower()
    if '最差' in prot or 'least' in p_low:
        # 三隊最差實質鎖定 #25–#29 且無樂透上限
        proj = max(proj, 25.0)
        val = pick_slot_value(proj, rnd=rnd) * disc * 0.85
    elif 'top-16' in p_low or 'top-20' in p_low:
        val *= 0.82
    elif 'top-14' in p_low or 'lottery' in p_low or 'top-10' in p_low:
        val *= 0.86
    elif 'top-8' in p_low or 'top-5' in p_low or 'top-4' in p_low:
        val *= 0.93

    # 互換權（Swap）的額外價值（不含原本自有的那一支，此處因為帳本上標記在自有籤上，代表「該籤＋互換升級」的總價值）
    if is_swap:
        val = val * 1.12

    return {
        'id': pick['id'],
        'year': year,
        'round': rnd,
        'orig': orig,
        'projPick': round(proj, 1),
        'prot': prot,
        'swap': is_swap,
        'tv': round(val, 1),
    }


def _f(v, default=None):
    try:
        return float(v) if v not in (None, '') else default
    except (TypeError, ValueError):
        return default


def build_trade_data(live_dir: Path | None = None) -> dict:
    live_dir = live_dir or _latest_live_dir()
    meta = json.loads((live_dir / 'meta.json').read_text(encoding='utf-8')) if (live_dir / 'meta.json').exists() else {}
    rows = list(csv.DictReader((live_dir / 'ranking.csv').open(encoding='utf-8')))
    # 套用與名單頁完全一致的顯示尺
    drows = sn.display_rows(rows)

    salaries = load_salaries()
    ages = load_ages()
    ratings_doc = json.loads(RATINGS_PATH.read_text(encoding='utf-8')) if RATINGS_PATH.exists() else {}
    picks_doc = json.loads(PICKS_PATH.read_text(encoding='utf-8')) if PICKS_PATH.exists() else {'teams': {}}

    # 建立球隊戰力索引
    ratings_by_team: dict[str, dict] = {}
    raw_teams = ratings_doc.get('teams') or {}
    t_iter = raw_teams.values() if isinstance(raw_teams, dict) else raw_teams
    for t in t_iter:
        abbr = t.get('abbr')
        if abbr:
            ratings_by_team[abbr] = t

    # 依預測勝場排 1（最弱，#1 順位）到 30（最強，#30 順位）
    sorted_weak = sorted(
        TEAM_ZH.keys(),
        key=lambda a: (ratings_by_team.get(a, {}).get('today', {}).get('predWins') or 41.0),
    )
    team_pred_rank = {abbr: float(i + 1) for i, abbr in enumerate(sorted_weak)}

    # 建構每位球員的標準化資料
    players_by_team: dict[str, list[dict]] = {t: [] for t in TEAM_ZH}
    all_players: dict[str, dict] = {}

    for r in drows:
        team = (r.get('team') or '').upper().strip()
        if team not in TEAM_ZH:
            continue
        pid = str(r.get('playerId') or '')
        name = r.get('name', '').strip()
        pos = (r.get('pos') or 'SF').upper().strip()
        ovr = _f(r.get('ovr'), 60.0)
        mpg = _f(r.get('MPGhat'), _f(r.get('MPG0'), 10.0)) or 0.0
        n_games = int(_f(r.get('N'), 0) or 0)
        ht_in = _f(r.get('heightInches'), 78.0) or 78.0

        # 合併屬性（同 lite_cells.py 權重）
        def wavg(pairs):
            have = [(w, _f(r.get(k))) for k, w in pairs if _f(r.get(k)) is not None]
            sw = sum(w for w, _ in have)
            return round(sum(w * v for w, v in have) / sw, 1) if sw else 65.0

        outside = wavg([('threeValue', 0.55), ('mid', 0.25), ('ft', 0.20)])
        inside = wavg([('short', 0.60), ('foulDraw', 0.40)])
        handle = round(_f(r.get('creation'), 65.0), 1)
        play = wavg([('pass', 0.70), ('tovSkill', 0.30)])
        perim = wavg([('onBall', 0.60), ('pressure', 0.40)])
        rim = round(_f(r.get('help'), 65.0), 1)
        reb = round(_f(r.get('rebound'), 65.0), 1)

        # 薪資配對
        nk = _norm_name(name)
        srec = salaries.get(nk) or salaries.get(NAME_ALIASES.get(nk, ''))
        if srec:
            sal = srec['sal']
            yrs = srec['yrs']
            gtd = srec['gtd']
            future_m = [v / 1e6 for v in (srec.get('future') or [sal])]
            sal_est = False
        else:
            sal = CBA_2026_27['minSalaryEst']
            yrs = 1
            gtd = sal
            future_m = [sal / 1e6]
            sal_est = True

        age = ages.get(pid, 23.0)
        tv_info = calc_player_trade_value(ovr, age, sal / 1e6, yrs, mpg, future_m=future_m)

        pobj = {
            'id': pid,
            'name': name,
            'team': team,
            'pos': pos,
            'pg': pos_group(pos),
            'age': age,
            'ht': round(ht_in, 1),
            'ovr': round(ovr, 1),
            'mpg': round(mpg, 1),
            'g': n_games,
            'sal': sal,
            'yrs': yrs,
            'gtd': gtd,
            'salEst': sal_est,
            'tv': tv_info['tv'],
            'tvBreak': {
                'talent': tv_info['talent'],
                'age': tv_info['ageAdj'],
                'contract': tv_info['contractAdj'],
                'fairM': tv_info['fairSalM'],
            },
            'attrs': {
                'outside': outside,
                'inside': inside,
                'handle': handle,
                'play': play,
                'perim': perim,
                'rim': rim,
                'reb': reb,
            },
        }
        players_by_team[team].append(pobj)
        all_players[pid] = pobj

    # 計算 30 隊團隊屬性、薪資、OVR、選秀權與需求診斷
    teams_out: dict[str, dict] = {}
    for abbr in sorted(TEAM_ZH.keys()):
        plist = sorted(players_by_team[abbr], key=lambda x: (-x['ovr'], -x['mpg']))
        rt = ratings_by_team.get(abbr, {})
        today = rt.get('today') or {}

        # 用固定 240 分鐘 10 人輪替槽位權重算球隊總評與各維度屬性（嚴格單調，換入更強球員絕不拉低總評）
        rot = [p for p in plist if p['mpg'] >= 4.0][:10] or plist[:10]
        ws = ROT_WEIGHTS[:len(rot)]
        tot_w = sum(ws) or 1.0
        t_attrs = {}
        for k, _, _ in TEAM_ATTR_META:
            t_attrs[k] = round(sum(p['attrs'][k] * w for p, w in zip(rot, ws)) / tot_w, 1)
        t_ovr = round(sum(p['ovr'] * w for p, w in zip(rot, ws)) / tot_w, 1)

        # 團隊薪資與陣容人數（排除估算雙向合約若超過 15 人，計算標準合約人數）
        non_est = [p for p in plist if not p['salEst']]
        roster_cnt = min(15, max(len(non_est), min(len(plist), 15)))
        payroll = sum(p['sal'] for p in plist)

        if payroll >= CBA_2026_27['apron2']:
            cap_tier = '2nd Apron'
        elif payroll >= CBA_2026_27['apron1']:
            cap_tier = '1st Apron'
        elif payroll >= CBA_2026_27['tax']:
            cap_tier = 'Tax'
        elif payroll >= CBA_2026_27['cap']:
            cap_tier = 'Over Cap'
        else:
            cap_tier = 'Cap Space'

        # 該隊選秀權估值
        tpicks_raw = (picks_doc.get('teams') or {}).get(abbr) or {'firsts': [], 'seconds': []}
        firsts = [value_draft_pick(p, team_pred_rank) for p in tpicks_raw.get('firsts') or []]
        seconds = [value_draft_pick(p, team_pred_rank) for p in tpicks_raw.get('seconds') or []]

        # 位置結構（輪替內 G / W / B 的加權 OVR，供自動匹配判斷位置需求）
        pos_strength = {}
        for pg in ('G', 'W', 'B'):
            sub = [p for p in rot if p['pg'] == pg]
            if sub:
                sw = sum(p['mpg'] for p in sub)
                pos_strength[pg] = round(sum(p['ovr'] * p['mpg'] for p in sub) / sw, 1) if sw else 60.0
            else:
                pos_strength[pg] = 55.0

        teams_out[abbr] = {
            'abbr': abbr,
            'zh': TEAM_ZH[abbr],
            'w': int(rt.get('W', 0) or 0),
            'l': int(rt.get('L', 0) or 0),
            'ortg': round(float(today.get('ortg', 0.0) or 0.0), 1),
            'drtg': round(float(today.get('drtg', 0.0) or 0.0), 1),
            'net': round(float(today.get('net', 0.0) or 0.0), 1),
            'predWins': round(float(today.get('predWins', 41.0) or 41.0), 1),
            'ovr': t_ovr,
            'attrs': t_attrs,
            'payroll': payroll,
            'capTier': cap_tier,
            'rosterCount': roster_cnt,
            'posStrength': pos_strength,
            'players': plist,
            'picks': {
                'firsts': firsts,
                'seconds': seconds,
                'firstCount': len(firsts),
                'secondCount': len(seconds),
                'totalPickTv': round(sum(p['tv'] for p in firsts) + sum(p['tv'] for p in seconds), 1),
            },
        }

    # 計算各屬性在 30 隊中的排名（1=最強, 30=最弱），自動標記每隊前 3 大需求短板
    for k, _, _ in TEAM_ATTR_META:
        ranked = sorted(teams_out.keys(), key=lambda a: -teams_out[a]['attrs'][k])
        for idx, a in enumerate(ranked):
            teams_out[a].setdefault('attrRanks', {})[k] = idx + 1

    # 位置短板也排名
    for pg in ('G', 'W', 'B'):
        ranked = sorted(teams_out.keys(), key=lambda a: -teams_out[a]['posStrength'][pg])
        for idx, a in enumerate(ranked):
            teams_out[a].setdefault('posRanks', {})[pg] = idx + 1

    for abbr, td in teams_out.items():
        # 最弱的 2 個屬性 + 最弱的位置
        weak_attrs = sorted(td['attrRanks'].items(), key=lambda kv: -kv[1])[:2]
        weak_pos = max(td['posRanks'].items(), key=lambda kv: kv[1])
        td['needs'] = {
            'attrs': [k for k, _ in weak_attrs],
            'pos': weak_pos[0],
        }

    # 今日焦點交易回顧（2026-12-11 NOP ↔ BKN: Trey Murphy III + Jordan Poole ↔ Michael Porter Jr. + Terance Mann + 2 FRP + 2 SRP）
    def find_pid(substr: str) -> str | None:
        s = substr.lower()
        for pid, p in all_players.items():
            if s in p['name'].lower():
                return pid
        return None

    featured = {
        'date': '2026-12-11',
        'title': '鵜鶘 ↔ 籃網重磅交易回顧',
        'subtitle': 'Trey Murphy III ＋ Jordan Poole ↔ Michael Porter Jr. ＋ Terance Mann ＋ 2 首輪 ＋ 2 次輪',
        'teamA': 'NOP',
        'teamB': 'BKN',
        # A (NOP) 送去 B (BKN) 的資產
        'aOutPlayers': [x for x in [find_pid('Trey Murphy'), find_pid('Jordan Poole')] if x],
        'aOutPicks': [],
        # B (BKN) 送去 A (NOP) 的資產（2027 NYK Top-16 prot. 首輪、2029 HOU/PHX/DAL 最差首輪、2027 LAL 次輪、2028 BKN 次輪）
        'bOutPlayers': [x for x in [find_pid('Michael Porter'), find_pid('Terance Mann')] if x],
        'bOutPicks': [
            value_draft_pick({'id': '2027-R1-NYK', 'year': 2027, 'round': 1, 'orig': 'NYK', 'projPick': 23, 'prot': 'Top-16 保護 (via NYK)', 'swap': False}, team_pred_rank),
            value_draft_pick({'id': '2029-R1-PHX', 'year': 2029, 'round': 1, 'orig': 'PHX', 'projPick': None, 'prot': 'HOU/PHX/DAL 最差順位', 'swap': False}, team_pred_rank),
            value_draft_pick({'id': '2027-R2-LAL', 'year': 2027, 'round': 2, 'orig': 'LAL', 'projPick': 52, 'prot': 'via LAL', 'swap': False}, team_pred_rank),
            value_draft_pick({'id': '2028-R2-BKN', 'year': 2028, 'round': 2, 'orig': 'BKN', 'projPick': 40, 'prot': 'via BKN', 'swap': False}, team_pred_rank),
        ],
    }

    return {
        'generatedAt': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
        'dataCutoff': meta.get('dataCutoff', live_dir.name),
        'version': meta.get('version', 'inseason 0.3.0'),
        'cba': CBA_2026_27,
        'rotWeights': ROT_WEIGHTS,
        'attrMeta': [{'key': k, 'zh': zh, 'tip': tip} for k, zh, tip in TEAM_ATTR_META],
        'teams': teams_out,
        'featuredTrade': featured,
    }


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if not a:
        print('Usage: python scripts/build_trade_data.py <out.json> [live_dir]', file=sys.stderr)
        return 1
    out = Path(a[0])
    live_dir = Path(a[1]) if len(a) > 1 else None
    doc = build_trade_data(live_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'Wrote {out} ({out.stat().st_size:,} bytes), teams={len(doc["teams"])}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
