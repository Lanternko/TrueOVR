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

## 口播（T3 手機用）

每輪最終回覆的完整文字、表格、圖照舊，另在最後附一則日文口播：
1. 先寫 70–100 字日文（約 15–20 秒），只講結論、必須知道的事、要使用者決定的事；沒有待決就說沒有，不硬湊問題。口播提到的事，文字版一定也要有。
2. 送出最終回覆前執行 `python D:/Projects/CODING/t3-voice/say.py "日文"`（逾時設 120 秒；平常幾秒，5090 忙時約 45 秒）。
3. 把印出的 `![voice](…mp3)` 原樣貼在回覆最後一行。印出 `VOICE_SKIPPED` 就照常回覆，最後註明「本次無口播」，不重試。

子 agent、派工子 session、無人值守排程與中途進度訊息都不做口播。
