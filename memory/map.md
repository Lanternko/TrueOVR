# 程式與資料流
以 repo 根目錄為準。部分 reports/ 和新版賽程程式只在部署工作區存在，先確認本機檔案與版本，缺檔時不可推定已上線。先用 rg -n 搜尋下列函式或旗標，再讀命中附近。檔名中的編號未必等於部署版本。

## 網站
設計以 docs/DESIGN.md 為準。scripts/season_nav.py 導覽與改版說明，scripts/site_header.py 整合交易與排行。scripts/build_card_viewer.py 提供正式卡與共用提示，scripts/build_inseason_viewer.py 讀賽中排名產生名單頁，scripts/enrich_roster_viewer.py 補顯示資料。scripts/rank_view.py 看 seasonNet 與三種排行。驗收桌機首屏、窄螢幕、互動和資料一致性。純 UI 不動權重、版號與發布。

## 交易
scripts/build_trade_data.py → scripts/trade_view.py 的 embed。合法性找 evaluateSide、checkStepien，估值找 isRebuilding、starVeto、tradeWill，自動配對找 runAutoMatch，畫面找 verdict、renderSim、renderReview。例：調比較條先定位樣式和 verdict，免讀配對演算法。

## 球員
reports/ovr-inseason-2026-27/live/ 下 run_c4_live_rookie.py 呼叫 e334_ovr_live.py → ranking.csv → 名單頁。新秀消融見 reports/E350-rookie-ovr-blend/report.md。權重在 reports/E352-rookie-pick-exp-kcur/weights_prod，混合見 reports/E351-zero-card-exp-kcur/report.md。新秀位置查 rookies-detail.json 的 ovrPos。
**屬性有沒有隨本季更新（硬規則，L-117 再犯過）**：onBall、help、壓迫、切入、long、creation、threeValue、MPG、用人層老將全是四季滑動窗口、含本季，新秀 onBall／help 用當季值；**不是凍結**。凍結的只有常數／係數與 physique、stamina 等少數項。不准看 `meta.json` 的 `frozenAttrs`、F-063、archive 舊 handoff 就說「防守整季凍結」；要回答先看 R-076／R-114／R-118／R-128。

**評分與版號硬規格（2026-11-24 判例補入）**：
- 所有算法一律四季滑動窗口，不分正式／beta、新秀／老將，不開雙軌特例；沒打的場次忽略，不補 0 分鐘（L-126）。
- 2K、薪水只當評估指標，不合成進公式；卡片的目標從 EPM、LEBRON 等一體化數據比較後選；RAPM 太吵，只小量參考（R-093）。
- 版號只有驗收過的公式改動才升 patch，小改動用字母，資料更新不算版本（R-064）；新賽季頁與正式卡用同一個版號；換版就淘汰舊路徑，不留並行舊版。

## 球隊與預測
scripts/daily_inseason_update.py → scripts/team_ratings_daily.py → data/season-source-2026-27/team-ratings.json。T 特徵看 reports/E229-transformer-vs-m0-forward/e229_live.py，排行混合看 scripts/actual_blend.py。step_game_predictions → scripts/predict_upcoming_games.py → data/game-pred-v6-params.json。回測見 reports/E354-pregame-info-backtest/。實際分鐘只供事後診斷，對外列賽前紀錄。

## 發布
scripts/daily_inseason_update.py 的 --shell 會發布，僅在授權時使用。--dry-run 不推送但仍會建置。正式發布依 README.md 版號與五道門、L-034／140／152 核對預設與回退、狀態板、賽中先驗、網站及雜湊。資料更新不升版。發布與提交各自需要授權。測試 npm test，狀態查 python reports/status/status_snapshot.py。
