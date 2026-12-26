# TrueOVR 整合重構總規格書（v2.0 — 納入 Opus 5.6 全部 11 項 P0 審查修訂）

> **狀態**：已通過 PM 與 Claude Opus 5.6 架構／審美審查並完成全部 11 條 P0 修訂，作為所有資料匯出、前端開發與審查驗收的唯一真相來源（Single Source of Truth）。

---

## 0. 北極星目標與硬性紅線

### 北極星目標
打造**單一整合、手機優先（Mobile-First）的 NBA 戰力與數據 App**（單一 Repo、GitHub Pages 靜態部署、Vite + React + TypeScript）：
- **在 390px 手機上比 Yahoo Fantasy Basketball 更直覺、更快找到資料**：核心查詢 1～2 次點擊直達，**賽程 ↔ 球隊 ↔ 球員 ↔ 交易**無縫互跳且返回保留捲動與篩選狀態。
- **資料比 Yahoo Fantasy 更深更全**：傳統逐場與整季統計 ＋ TrueOVR 獨家 OVR／能力值拆解、模型攻防效率、30 隊 7 維長短板、V6 賽前勝率預測與完整 CBA 交易模擬器。

### 範疇與架構紅線
- **第一版明確移除（決策 B）**：`/scout` 小眾工具（薪資散佈圖、自由選軸、攻防權重滑桿、Fit 敏感度、A/B 進階 100 筆包裹搜尋、單場異常柱狀圖、Dallas 示範與導覽）。保留主站全部核心能力（含原有 `runAutoMatch` 自動配對、焦點交易 `rewind/unrewind`、30 隊總覽）。
- **共用工作樹紅線（決策 A）**：新前端獨立建置於 `web/`，資料匯出獨立於 `scripts/export_web_data.py`，不改動既有模型公式、權重、版號、`reports/`、`memory/` 或他人未提交檔案；未獲使用者授權不 commit、push 或切換正式發布。
- **專案硬規則**：
  - `docs/DESIGN.md`：**嚴禁任何左側色條裝飾**（含 hover 狀態也不准加左側 2px 金線）、**減色原則**、**比較條同起點（由左往右，防守效率反轉為條越長＝越好）**、桌機交易首屏一頁看完核心資訊。
  - `R-057`：`stamina` 嚴禁進入公開展示 JSON 或畫面。
  - `R-062`：單場評分僅供顯示，不回寫 OVR。
  - `R-207`：只有「**整季預期**」顯示預測勝場；「全員健康」與「今日陣容」不放預測勝場。
  - `L-117`：能力值為含本季滑動窗口，不得標為整季凍結。
  - 前端不重算 OVR、不二次套用 `display_scale`、不自訂勝率公式（缺 V6 預測顯示「尚無預測」）。

---

## 1. 資訊架構（IA）與導覽（P0-1, P0-2, P0-10）

### 1.1 四大主分頁（按「對象」切分，零重複入口）
手機底部固定 4 格 Tab Bar（高 `60px` + `env(safe-area-inset-bottom)`，每格寬 `97.5px` @ 390px）；桌機頂部 `56px` 黏頂深黑 Header（`#030406`、保留五格薄荷綠評分環 + 白色 Righteous `TrueOVR` 字標）。

| 分頁 | 路由 | 內容定位 |
|---|---|---|
| **賽程**（首頁） | `/`、`/games/`、`/games/YYYY-MM-DD/`、`/games/YYYY-MM-DD/:gameId/` | **預設首頁 `/`**＝今日賽程＋**頂部整條全域搜尋框**。含 7 天滑動日曆、今天按鈕、球隊篩選（含上一場／下一場）、V6 賽前勝率與分差區間、Live 比分與完賽 Box Score。 |
| **球隊** | `/teams/`、`/teams/:abbr/` | `/teams/`＝30 隊戰力清單（整季預期／今日陣容／全員健康三口徑，手機純清單不做卡片）；點擊任一隊進 **Team Hub**（攻防排名、7 維長短板、隊內領先、輪換名單、球隊賽程）。 |
| **球員** | `/players/`、`/players/:id/` | 頂部固定切換 **`[能力｜數據]`**（取消「精選報告／完整能力表」重複切換，共用搜尋、位置、球隊、排序與捲動位置；賽季切換 `2026-27 / 2025-26` 僅放球員頁內）。點任一球員進 **Player Profile**。 |
| **交易** | `/trade/`、`/trade/:abbr/` | 三子頁 `[交易模擬｜30 隊總覽｜焦點交易]`；完整 CBA 合法性、雙方意願、自動配對（Web Worker）與焦點交易 `rewind/unrewind`。 |

### 1.2 首頁與台灣時間規則（P0-2）
- 「今天」沿用 `scripts/games_view.py:176` 的**台灣時間（UTC+8）**判定規則（美東晚間比賽對應台北隔日早上），開賽時間預設顯示台灣時間，設定可切換美東時間。
- 當天無比賽時，直接顯示**最近一個完賽日結果**與**下一批即將開打賽程**，不得出現空白頁。
- 首頁頂部直接提供**整條搜尋輸入框**（非僅圖示）；其餘分頁於 Header 右側提供搜尋圖示（桌機支援 `/` 快捷鍵）。搜尋涵蓋所有 504+ 名球員（含未有 OVR 的已出賽球員）、30 隊中英文名與縮寫、常見球星中文別名，點擊 1 步直達詳情頁。

### 1.3 路由相容與 GitHub Pages 404（P0-10）
- 支援正式路徑：`/`、`/games/`、`/games/:date/`、`/games/:date/:gameId/`、`/teams/`、`/teams/:abbr/`、`/players/`、`/players/:id/`、`/trade/`、`/trade/:abbr/`。
- 舊路徑自動重導向：
  - `/rank/` → `/teams/`
  - `/rank/:abbr/` → `/teams/:abbr/`
  - `/stats/` → `/players/?view=stats`
  - `/scout/` → `/`
  - `/2025-26.html` → `/players/?season=2025-26`
  - `/teams.html` → `/teams/`
  - 舊 hash：`#rank` → `/teams/`、`#games` → `/games/`、`#trade` → `/trade/`、`#team` → `/teams/`
- `web/public/404.html` 擴充辨識所有前端路由，透過 `sessionStorage['bbac.spa']` 保存完整 `pathname + search + hash` 並還原。建置腳本後續可為 30 隊與主要球員輸出極小靜態入口以支援社群預覽（OG tags）。

---

## 2. 首屏高度預算與頁面規格（P0-3, P0-5, P0-6）

> **真實手機首屏基準**：Safari 工具列展開時可見區域 **`390 × 664px`**，扣除頂部眉頭 `52px` 與底部 Tab Bar `60px`，可用內容高度 **`552px`**。所有頁面必須以此為硬預算設計。

### 2.1 Player Profile（`/players/:id/`）— 首屏必露 3–5 場近期比賽
390×664 高度分配（總計 ≤ 552px 內已顯示近 3–5 場）：
1. **精簡身分＋主 OVR 合併列（~92px）**：左 `60px` 圓形頭像（`headshot-eyeline.json` 定位）｜中：姓名（20/700）＋隊名（可點進 Team Hub）／位置／身高／傷病狀態｜右：主 OVR（`44–48/800`，全頁唯一能力色）＋聯盟／同位置名次。
2. **攻防雙數字單行摘要（~36px）**：`進攻 +4.8 (#6) · 防守 +2.1 (#19) · 近況 ↑2.4`（純數字＋極精簡語意符號，雙條移至「能力值」分頁，絕不佔用首屏高度）。
3. **子分頁＋區間合併列（~44px）**：左側 `[近況｜能力｜數據]`，右側（在近況／數據分頁時）`[5場｜10場｜全部]` 整合在同一列。
4. **近期比賽表（~380px 可視空間）**：
   - 表頭上方緊貼一行 **「本季平均」**（`MIN / PTS / REB / AST / TS%`），取代原本佔高 68px 的四格快覽卡片。
   - 下方緊接逐場表：固定「日期＋對手（純文字）」，右側顯示 `MIN / PTS / REB / AST / 評分`（橫滑看 `FG / 3PT / FT / STL / BLK / TOV / +/-`）。
   - **單一互動目標（P0-5）**：整列只有一個點擊動作＝**跳轉該場完整 Box Score（`/games/:date/:gameId/`）**，避免誤觸。
   - **結果**：表頭＋本季平均約 64px，剩餘 316px 以每列 44px 計算，**首屏穩定露出 5 場以上比賽**！
- **子分頁二「能力值」**：進攻／防守同起點雙條 → 精簡 8–10 維能力條（含聯盟基準點）→ 可展開詳細 16 維 → 點擊任一能力開 **Bottom Sheet** 顯示白話解釋、組成、原始數據與同位置百分位（不依賴長按或 hover）。支援 `99 / A+` 切換，允許超過 99，禁止顯示 `stamina`。
- **子分頁三「數據與趨勢」**：傳統＋效率（FG% / 3P% / FT% / TS% / eFG% / AST/TOV），可切 `場均 / 總計 / 每36`；下方 OVR 歷史折線（推估段用虛線標示，R-175）與單場評分趨勢分開呈現。
- **桌機 1440px**：頂部身分＋主 OVR＋整季數據單行條；下方左 7 欄「近 10 場完整 Box Score＋趨勢」、右 5 欄「能力值完整拆解」，首屏一次看完。

### 2.2 Team Hub（`/teams/:abbr/`）— 零重複、一眼懂攻防與長短板
390×664 高度分配（~552px）：
1. **球隊身分列（~76px）**：隊徽＋隊名（點開 Bottom Sheet 快速換隊）＋本季戰績＋傷兵人數。
2. **戰力與三口徑列（~76px）**：`[整季預期｜今日陣容｜全員健康]` 切換 ＋ 聯盟戰力排名 `#1 / 30`、淨效率 `+11.8`、**僅「整季預期」顯示預測勝場（R-207）**。
3. **攻防雙卡（~84px，P0-3 數字不打架）**：
   - 左卡「進攻」：主字 **`#3`**（20/700 聯盟排名）＋ 副行 `場均 121.3 分`（模型 ORTG 收於副標籤或展開詳情）。
   - 右卡「防守」：主字 **`#1`**（聯盟排名）＋ 副行 `場均失 108.5 分`。
4. **子分頁列（~44px）**：`[總覽｜輪換名單｜賽程]`。
5. **總覽首屏（~272px）**：刪除重複的 3 個文字特性標籤，**直接展示「最強 2 項＋最弱 2 項」同起點水平條**（每條僅顯示名稱、由左往右百分位條、`#排名`；點「展開全部 7 項」看完整 7 維：`外線 / 內線 / 持球 / 組織 / 外防 / 護框 / 籃板` 與聯盟平均差）。下方接隊內領先者（PTS / REB / AST / MIN）與近期／下一場賽程。
- **資料口徑硬規則（P0-6）**：球隊攻防效率、淨效率、勝場、傷兵與輪換一律只取 `teams-data.json`；`trade-data.json` 僅提供 7 維屬性（`attrs` / `attrRanks`）、總薪資與選秀權，絕不混用兩邊淨效率。

### 2.3 Players List（`/players/` — `[能力｜數據]` 雙視圖）
- 頂部固定分段控制 **`[能力｜數據]`** ＋ 賽季切換（`2026-27 / 2025-26`）＋ 位置／球隊／最低出賽門檻篩選（數據視圖預設 `≥10 場`，可切全部）。
- **取消 Podium（P0-5）**：省出首屏空間直接進排行榜。
- **390px 寬表不跳欄（P0-5）**：
  - 固定欄：「排名（28px）＋姓名縮寫／隊名位置（124px）」＋ **緊鄰姓名右側固定一格「目前排序指標」（56px，以高對比呈現）**；其餘欄位順序永遠固定，僅數據區水平捲動。
  - 上色規則（P0-4）：`能力` 視圖僅「目前排序欄」（預設 OVR）套用五級色階；`數據` 視圖僅 OVR 欄（若有）上色，其餘純白／灰階數字。

### 2.4 Games（`/games/`）與 Trade（`/trade/`）
- **賽程**：首頁 `/` 即賽程＋頂部整條搜尋框。7 天橫向日曆（熱區 ≥ 44px）＋今天按鈕＋球隊篩選（含上一場／下一場）。單場卡顯示隊徽、戰績、比分或開賽時間（台灣時間）、V6 預測勝率同起點雙條與分差區間（缺預測顯示「尚無預測」）。點比賽進單場完整 Box Score（含雙方得分王與賽前可用陣容對比），點球員直達 Player Profile、點隊徽直達 Team Hub。
- **交易（P0-5, P0-11）**：
  - 手機固定閱讀順序：**子分頁 `[交易模擬｜30 隊總覽｜焦點交易]` → 雙隊隊牌（含同起點意願條與意願文字，點隊牌開 Bottom Sheet 換隊）→ 送出資產清單（點「＋ 加入資產」統一用 Bottom Sheet 勾選球員／選秀權）→ 雙方戰力與薪資影響**。
  - **成交判定不重複**：僅固定於底部 Tab Bar 上方的 **48px 判定列**（顯示合規狀態＋「幫我找交易對象」＋點開詳情 Sheet 查看薪資／人數／Stepien／意願原因）。
  - 桌機 `1440×900`：三欄（左 36% A 隊、中 28% 判定與自動配對、右 36% B 隊），首屏完整呈現雙方意願、送出內容、能否成交與主要影響。
  - `runAutoMatch` 跑在 **Web Worker**，避免阻塞手機主執行緒。

---

## 3. 視覺設計系統與可驗收規則（P0-4）

### 3.1 色彩 Token
| Token | 色值 | 用途與對比度 |
|---|---|---|
| `--bg-header` | `#030406` | 深黑導覽眉頭 |
| `--bg-page` | `#090B0F` | 頁面底色 |
| `--bg-surface` | `#11151B` | 卡片與表格表面 |
| `--bg-raised` | `#191E26` | 浮層、Bottom Sheet、次級面板 |
| `--bg-active` | `#232B36` | 互動選中中性亮底（取代金色選中底） |
| `--line` | `#272D36` | 1px 分隔線 |
| `--text-primary` | `#F3F5F8` | 主文字、數字、選中態 |
| `--text-secondary` | `#B4BDC9` | 次要文字 |
| `--text-muted` | `#8F99A8` | 欄名、輔助標籤（≥ 4.5:1） |
| `--focus-ring` | `#FFFFFF` | 鍵盤焦點外框（2px solid） |
| `--sem-pos` | `#3DDC84` | 同意／補強／上升（柔底 `rgba(61,220,132,0.10)`） |
| `--sem-neg` | `#FF6B6B` | 違規／變弱／缺陣（柔底 `rgba(255,107,107,0.10)`） |

### 3.2 五級分數色階（金色僅給分數，不可用於按鈕或焦點！）
| 等級 | 四捨五入分數 | 色值 | 說明 |
|---|---:|---|---|
| T5（紫） | ≥ 100 | `#D2A8FF` | 聯盟頂尖超巨 |
| T4（金） | 90–99 | `#F2C94C` | 明星等級（**金色專屬分數**） |
| T3（藍） | 80–89 | `#62B0FF` | 優質先發 |
| T2（銀白） | 70–79 | `#E3E8EE` | 輪換主力 |
| T1（灰） | < 70 | `#7F8896` | 邊緣／替補（對比度 **5.11:1**，取代舊 `#6B7482`） |

### 3.3 可驗收減色與排版條文
1. **清單每列只上 OVR 色**（球員搜尋結果、輪換名單、數據榜等）。
2. **能力表只有目前排序欄上色**（其餘數值純白／灰階）。
3. **個人頁只有主 OVR 上色**（攻防數字、能力條與表格均走中性白灰階）。
4. **交易頁延續減色**：OVR ≥ 85 純白粗體、其餘灰白，語意色僅留「會同意 / 合規 / 補強 / 變弱 / 違規」。
5. **零左側色條**：全域禁止任何 `border-left` / `::before` 左側彩條（包含表格列 hover 狀態）。
6. **字級與間距**：
   - 字級：`48/800`（主 OVR）、`20/700`（頁標題、關鍵數字）、`15/500`（內文與表格）、`12/500`（輔助最小字級），全部數字啟用 `font-variant-numeric: tabular-nums`。
   - 字型：正文 `Segoe UI, "Microsoft JhengHei", system-ui, sans-serif`；品牌字標本地託管或系統字降級，不依賴阻斷式 `@import` Google Fonts。
   - 間距：`4 / 8 / 12 / 16 / 24px`；圓角：`8px`（控制項）／`12px`（卡片／Sheet）；所有可點擊操作熱區 **`≥ 44 × 44px`**。

---

## 4. 靜態 JSON 資料契約與分檔（P0-7, P0-8, P0-9）

所有輸出位於 `web/public/data/`，並由 `scripts/export_web_data.py` 產生。ID（`playerId`, `teamId`, `gameId`, `pickId`）一律為字串且保留前導零；禁止輸出 `stamina`、`NaN`、`Infinity`；所有顯示分數與 `display_scale` 皆於匯出端完成計算。

### 4.1 雙指標檔（避免每日主流程與 15 分鐘賽程流程互蓋）
- `data/manifest-core.json`（每日評分／球隊／交易管線更新）：
  ```ts
  type ManifestCore = {
    schemaVersion: 2;
    generatedAt: string;       // ISO UTC
    defaultSeason: "2026-27";
    seasons: Record<string, {
      cardVersion: string;
      ratingsCutoff: string;
      teamsCutoff: string;
      tradeCutoff: string | null;
      files: {
        playersIndex: string;  // hashed path e.g. "2026-27/players-index.<hash>.json"
        playersAttrs: string;
        teamsSummary: string;
        teamsDetail: string;
        trade: string | null;
        patchNotes: string;
      };
    }>;
  };
  ```
- `data/manifest-games.json`（15 分鐘賽程＋球員逐場統計管線更新）：
  ```ts
  type ManifestGames = {
    schemaVersion: 2;
    generatedAt: string;
    season: "2026-27";
    gamesUpdatedAt: string;
    statsCutoff: string;
    latestDate: string;        // YYYY-MM-DD
    files: {
      gamesToday: string;      // 首屏僅載入最近/當日賽程 (< 5KB gzip)
      gamesAll: string;        // 全季賽程索引
      statsPlayers: string;    // 全聯盟球員本季 + 近5/10 場統計聚合
      boxes: Record<string, string>;   // "2026-12": "2026-27/boxes/2026-12.<hash>.json"
      playerDir: string;       // "2026-27/players" -> 每人一檔 <playerId>.json（整季逐場 + 能力說明 + OVR 歷史）
      playerHashMap: string;   // "2026-27/players-hashes.<hash>.json" -> Record<playerId, filename>
    };
  };
  ```

### 4.2 核心實體型別契約
- **`players-index.json`**：`{ players: PlayerIndexItem[] }`
  - `id, name, shortName, teamAbbr, teamId, pos, ht, age, ovr, ovrRank, posRank, off, def, dOvr, gp, mpg, pts, reb, ast, tsPct, injury: { status, injury, returnDate } | null, rookie: boolean, ratingStatus: "rated" | "unrated", headshot: string | null, aliases?: string[]`
- **`players-attrs.json`**：`{ players: Record<string, PlayerAttrsDisplay> }`（不含 tooltips，僅清單與排序所需顯示值；所有分數皆已由 Python 端完成 `display_scale` 與精簡合併，剔除 `stamina`）
  - 含精簡 10 項（`offR, defR, play, reb, outside, inside, handle, offball, perim, rim`）與詳細 18 項（`threeValue, mid, ft, short, foulDraw, gravity, spot, cutroll, creation, pass, tovSkill, rebound, onBall, presDisplay, help, dbon, mpg, form`）。
- **`players/<id>.<hash>.json`**（每人一檔，約 0.5–3 KB gzip）：
  - `{ id, season, seasonStats, last5Stats, last10Stats, games: PlayerGameLog[], ovrHistory: { d: string, o: number, est?: boolean }[], attrTips: Record<string, AttrTipDetail>, offDefRank: { offRank: number | null, defRank: number | null } }`
- **`teams-summary.json`**：`{ lgOrtg, lgDrtg, injuriesStale, teams: TeamSummaryItem[] }`
  - `id, abbr, name, conf, wins, losses, ppg, oppPpg, pointDiff, nOut, season: TeamModeRating (含 predWins), today: TeamModeRating (無 predWins), full: TeamModeRating (無 predWins), attrs: Record<string, number>, attrRanks: Record<string, number>, attrLeagueAvg: Record<string, number>`
- **`teams-detail.json`**：`{ teams: Record<abbr, { rotationFull, rotationToday, injured, restored, leaders: { pts, reb, ast, min }, recentGames, nextGames, actual }> }`
- **`stats-players.json`**：`{ cutoff, minGpDefault: 10, players: PlayerStatsRow[] }`（含本季 `s`、近 10 場 `l10`、近 5 場 `l5` 累計／場均／每 36／命中率／TS%／eFG%／AST-TOV／+/-／場均評分）。
- **`games-today.json` / `games.json` / `boxes/YYYY-MM.json`**：沿用 `build_games_data.py` 結構，保留 `pred`（含 `ph, a, h, m, st, out`）與 `live` 狀態，補齊 `leaders`（雙方得分王）與完賽賽前預測。
- **`trade.json`**：直接對應 `build_trade_data.py` 最新完整結構（`cba, teams, rotWeights, attrMeta, featuredTrade, version, dataCutoff`）。

### 4.3 發布與一鍵回退規劃（尚未執行，待開發驗收後經授權接入）
- **三流程銜接**：
  1. 每日主流程（`daily_inseason_update.py`）：在 `step_trade_data` 後呼叫 `export_web_data.py --scope core`，更新 `manifest-core.json` 與雜湊檔。
  2. 15 分鐘賽程流程（`--games-only`）：呼叫 `export_web_data.py --scope games`，僅更新 `manifest-games.json`、`games-today`、`gamesAll`、當月 `boxes`、`statsPlayers` 與異動球員的 `players/<id>.<hash>.json`。
  3. 前端更新（`--shell`）：僅重新建置 `web/dist/` 並發布，沿用既有 `data/` 與 `manifest-*.json`。
- **快取安全與舊檔清理**：新雜湊檔先寫入，最後切換 `manifest-*.json`；保留最近 2 個版本的雜湊檔避免 600s 快取讀到 404，超過 2 版自動清理。
- **切換與回退**：初期可先在 `/v2/` 或 preview 驗收，正式切換時原舊站打包備份於前一 commit，任何異常 1 步 `git revert` 還原 `gh-pages`。

---

## 5. 交易引擎移植與 Golden Baseline 驗收（P0-11）

1. 先以獨立腳本 `scripts/gen_trade_golden.mjs` 載入現行 `scripts/trade_view.py` 內嵌引擎與最新有效 `trade-data.json`（取自 `origin/gh-pages:trade-data.json`），產出凍結輸入＋標準答案 `web/src/lib/trade/__tests__/golden-fixtures.json`，覆蓋：
   - 薪資匹配全部邊界（0 / 7.5M / 29M / 第一、第二土豪線 / 100K 容差 / 第二土豪線多人打包）。
   - 名單人數（11–16 人）、Stepien Rule（2027–2033 連續年份與既有行為鎖定）。
   - 輪換 240 分鐘重算、重建判定（38 勝 / 45%）、球星否決（5 分臨界）、六項動機與意願分數（-4 / 6 邊界）。
   - 自動配對 `runAutoMatch`（多個代表性包裹、補薪、補籤、去重排序）。
   - 焦點交易 `rewind` / `unrewind` 還原等價。
2. 實作 4 個純 TypeScript 模組（不依賴全域狀態、不突變輸入、回傳結構化代碼由 UI 組文案）：
   - `web/src/lib/trade/rules.ts`
   - `web/src/lib/trade/evaluate.ts`
   - `web/src/lib/trade/autoMatch.ts`（搭配 `worker.ts` 於 Web Worker 執行）
   - `web/src/lib/trade/featured.ts`
3. 100% 通過所有 Golden Baseline 測試後，才接入交易頁 UI。

---

## 6. 效能與品質驗收門檻

- 首頁 JS ≤ 90 KB gzip、首屏資料 ≤ 40 KB gzip；交易頁與圖表皆路由級懶載入（Code Splitting）。
- 390×664 手機無頁面級橫向溢出，所有可點擊操作 ≥ 44×44px，零左側裝飾色條，零鏡像反向條。
- 實機計時對標 Yahoo Fantasy 6 大任務，並由 **Claude Opus 5.6** 執行程式碼與視覺審美終審。
