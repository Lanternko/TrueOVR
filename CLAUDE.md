# TrueOVR 工作入口
繁體中文。大任務先說明目標、不可碰的部分與驗收方式。共用工作樹只改自己的部分，不覆蓋他人改動。未獲指示不 commit、push 或發布。不記錄金鑰、token 或 .env 值。

按任務選下表一列，從專案根目錄跑 `python -X utf8 memory/build_digest.py --topic 領域`，可合併多個領域。只讀對應文件或小節。一般問答與無關小改免載入記憶。

| 任務 | 領域 | 入口 |
|---|---|---|
| 網站外觀、互動 | ui | 必讀 docs/DESIGN.md 和 memory/map.md 的網站段 |
| 交易估值 | trade | memory/map.md 交易段，改畫面加 ui |
| 球員／球隊與預測 | player／team | memory/handoff.md、memory/map.md 對應段 |
| 訓練、回測、稽核 | 三軌用 --track player、team 或 games 取代 --topic，其他用 research 加對應領域 | memory/research.md、memory/handoff.md |
| 發版、每日更新 | deploy | memory/map.md 發布段 |
| 模擬引擎 | sim | src/，實驗加 research |
| 交接、派工、版本控制 | ops | memory/handoff.md，角色見 .claude/skills/role-*/ |
| 寫入記憶 | memory | memory/README.md 寫入規則 |

按 ID 查 memory/ 下的 lessons、rulings、findings、experiments。合併舊號查「舊 ID 對照」。新 E/F/L/R 先用 `python memory/claim_id.py 類別 "短名"` 領號。收工只更新有變動的交接事項。
