"""競技主題層（深色場館底；原「暖紙球探報告」版面）（只動外觀與版面，不碰資料與算分）。

接在 build_inseason_viewer.py／build_card_viewer.py 寫完檔、enrich 注入之後：
    import scout_theme; scout_theme.apply_file(out)
做三件事：
1. 名單頁換成深色競技配色（籃球橘重點、斜體窄字數字、評分分級色）；戰力排行、賽程沿用深色原版。
2. 名單頁預設改成「報告」清單（球風快捷鈕、八項微柱、展開後雙人雷達對比），原本的完整表格留作切換。
3. 戰力排行的方法說明移到頁底折疊區、表頭單行。
開關：DEFAULT（目前 '0'＝未上線，等使用者確認）；環境變數 SCOUT_THEME=1／0 可臨時開關。
"""
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSET = HERE / 'scout_theme'
MARK = '<!-- scout-theme -->'
# 上線開關：使用者確認截圖前先關著（每日排程會直接發布工作目錄產物），確認後改成 '1'
DEFAULT = '1'
FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
         'family=Barlow+Condensed:wght@500;600;700;800&display=swap">')


# 首次載入防閃：主題套好前整頁只顯示深色底；主題腳本跑完（或解析完成，防腳本出錯）再顯示
BOOT_HEAD = ('<style id="scout-boot">html{background:#0B0D10}html.sc-boot body{visibility:hidden}</style>'
             '<script>(function(d){d.classList.add("sc-boot");document.addEventListener("DOMContentLoaded",'
             'function(){d.classList.remove("sc-boot")})})(document.documentElement)</script>')
BOOT_DONE = 'document.documentElement.classList.remove("sc-boot")'


def _read(name):
    return (ASSET / name).read_text(encoding='utf-8')


def apply(html):
    if os.environ.get('SCOUT_THEME', DEFAULT) != '1' or MARK in html:
        return html
    main_css, rank_css, games_css, js = (_read(n) for n in ('main.css', 'rank.css', 'games.css', 'scout.js'))

    # 戰力排行：方法說明移到頁底折疊區；表頭第二行中文拿掉（改放 title）
    a, b = html.find('<template id="rankTpl">'), html.find('<template id="gamesTpl">')
    if 0 <= a < b:
        rk = html[a:b]
        meta = '<div class="meta" id="meta"></div>'
        note = '<div class="note" id="note"></div>'
        if meta in rk and note in rk:
            rk = rk.replace(meta, '', 1)
            rk = rk.replace(note, '<details class="how"><summary>這個排行怎麼算</summary>' + meta + note + '</details>', 1)
        for old, new in (('<h1>Power Ranking</h1>', '<h1>戰力排行</h1>'),
                         ('>NetRtg<span class="zh">淨效率</span>', ' title="每百回合淨勝分">淨效率'),
                         ('>OffRtg<span class="zh">進攻</span>', ' title="每百回合得分">進攻'),
                         ('>DefRtg<span class="zh">防守</span>', ' title="每百回合失分">防守'),
                         ('>戰績<span class="zh">W-L</span>', '>戰績'),
                         ('>預測勝場<span class="zh">全季</span>', ' title="預測全季勝場">預測勝場'),
                         ('>傷兵<span class="zh">不可用</span>', ' title="目前不能上場的人數">傷兵')):
            rk = rk.replace(old, new, 1)
        rk = rk.replace('<div class="rkroot">', '<style>' + rank_css + '</style><div class="rkroot">', 1)
        html = html[:a] + rk + html[b:]
    # 展開區的英文術語換成中文（這段程式在模板外）
    for old, new in (("chip('OffRtg',", "chip('進攻效率',"), ("chip('DefRtg',", "chip('防守效率',"),
                     ("chip('NetRtg',", "chip('淨效率',"),
                     ('<small>Probable 照常上場</small>', '<small>列「可能出賽」的照常上場</small>')):
        html = html.replace(old, new, 1)
    b = html.find('<template id="gamesTpl">')
    if b >= 0:
        e = html.find('</template>', b)
        gm = html[b:e].replace('<div class="gwroot">', '<style>' + games_css + '</style><div class="gwroot">', 1)
        html = html[:b] + gm + html[e:]

    tail = (MARK + FONTS + '<style id="scout-theme">' + main_css + '</style><script>' + js + '</script>'
            + '<script>' + BOOT_DONE + '</script>')
    i = html.rfind('</body>')
    html = html[:i] + tail + html[i:] if i >= 0 else html + tail
    # 開頭先蓋住：頁面 5MB、主題在最尾端，沒蓋的話瀏覽器邊解析邊畫，會先閃出舊版面（2026-12-17）
    j = html.find('<meta charset="utf-8">')
    j = j + len('<meta charset="utf-8">') if j >= 0 else 0
    return html[:j] + BOOT_HEAD + html[j:]


def apply_file(path):
    p = Path(path)
    s = p.read_text(encoding='utf-8')
    t = apply(s)
    if t != s:
        p.write_text(t, encoding='utf-8')
    return p


if __name__ == '__main__':
    import sys
    for f in sys.argv[1:]:
        apply_file(f)
        print('scout theme →', f)
