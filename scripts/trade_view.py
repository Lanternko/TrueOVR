"""交易分頁（嵌進名單頁當第四個檢視，網址 /trade/）。
架構照 rank_view.py / games_view.py：Shadow DOM 隔離樣式、資料放獨立 JSON（trade-data.json，由 build_trade_data.py 產生）。
版面（使用者 2026-12-14：「太醜，要遊戲化（2K、GTA）、清晰文字、直觀操作」）：
  交易機：兩隊對戰式隊牌（隊徽、隊色、點隊牌換隊）→ 雙方「送出」托盤（球員小卡）→ 判定面板（能不能成交＋誰賺＋不成交的原因與修法）
          → 兩隊名單（點一下加入／移除）→ 幫我找交易對象（自動配對）。有勾選時底部固定一條判定列。
  30 隊總覽：屬性、薪資、首輪數，點列展開。
  焦點交易：當週大交易的拆解，可一鍵帶入交易機。
用語：「TV」一律寫「交易價值／價值」；薪資門檻用台灣慣用的「薪資上限／奢侈稅線／第一、第二土豪線」；不用 emoji。

對外 API：window.PureTrade = {ensure(), open(arg), hash()}，檢視切換由 site_header.JS 負責。"""

STYLE = """@import url("https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&display=swap");
*{box-sizing:border-box}
:host{--nf:"Barlow Condensed","Arial Narrow",Impact,sans-serif;--ok:var(--s-up,#3DDC84);--bad:var(--s-down,#FF5A5F);--warn:#F2C94C;
  --c1:#111620;--c2:#171D26;--ln:#252D39;--ln2:#1C232D;--ink:#EEF1F5;--ink2:#A2ACBA;--ink3:#6B7585;display:block}
.trroot{color:var(--ink);font-family:var(--f-body);font-size:15px}
.trroot,.trroot *{font-style:normal}
.trw{max-width:1360px;margin:0 auto;padding-block:8px 120px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:18px}
@media (min-width:641px){.trw{max-width:min(1360px,calc(var(--tw,1328px) + 32px))}}
button{font:inherit;color:inherit}
button:focus-visible{outline:2px solid #fff;outline-offset:2px}
.num{font-family:var(--nf);font-variant-numeric:tabular-nums}
.t6{color:var(--t6,#C9A2FF)}.t4{color:var(--t4,#F2C94C)}.t3{color:var(--t3,#5CB8FF)}.t2{color:var(--t2,#E9EDF2)}.t1{color:var(--t1,#7F8896)}
.up{color:var(--ok)}.dn{color:var(--bad)}.mu{color:var(--ink3)}

/* 頁首：大標題＋主機選單式分頁 */
.hd{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;border-bottom:3px solid var(--ink);padding-bottom:12px;flex-wrap:wrap}
h1{margin:0;font:900 4rem/.95 var(--f-body);letter-spacing:.02em}
.subtabs{display:flex;gap:4px;padding:4px;border-radius:999px;background:rgba(255,255,255,.05)}
.subtabs button{background:none;border:0;border-radius:999px;color:#7D8796;font-weight:700;font-size:1rem;padding:9px 20px;cursor:pointer;white-space:nowrap;transition:color .15s,background-color .15s}
.subtabs button:hover{color:#fff;background:rgba(255,255,255,.07)}
.subtabs button[aria-selected="true"]{color:#fff;background:rgba(255,255,255,.1);box-shadow:inset 0 0 0 2px #fff}

/* 斜切標題牌 */
.kick{display:inline-block;font:800 15px/1 var(--nf);letter-spacing:.08em;text-transform:uppercase;color:#0A0D12;background:#fff;padding:6px 16px 5px;white-space:nowrap;clip-path:polygon(6px 0,100% 0,calc(100% - 6px) 100%,0 100%)}
.kick.tc{background:var(--tc);color:#fff}
.sec-hd{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.sec-hd h2{margin:0;font:800 1.35rem/1.2 var(--f-body);display:flex;align-items:center;gap:12px}

/* 按鈕 */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;padding:0 18px;border-radius:999px;border:1px solid var(--ln);background:var(--c2);font-weight:700;font-size:.95rem;cursor:pointer;white-space:nowrap;transition:background-color .15s,border-color .15s,transform .15s}
.btn:hover{border-color:#fff;background:#1E2530}
.btn.pri{background:#fff;color:#0A0D12;border-color:#fff}
.btn.pri:hover{background:#E4E8EE}
.btn.sm{min-height:34px;padding:0 14px;font-size:.88rem}
.btn.ghost{background:none}

/* 焦點交易橫幅 */
.banner{display:flex;align-items:center;gap:16px;padding:14px 18px;background:var(--c1);border:1px solid var(--ln);border-left:4px solid #fff;flex-wrap:wrap}
.banner .bt{flex:1;min-width:240px;font-weight:700;font-size:1.02rem;line-height:1.45}
.banner .bt small{display:block;color:var(--ink2);font-weight:500;font-size:.88rem}

/* 隊牌：兩隊對戰 */
.vs{display:grid;grid-template-columns:minmax(0,1fr) 64px minmax(0,1fr);align-items:stretch;gap:0}
.vs-mid{display:flex;align-items:center;justify-content:center;font:800 1.8rem/1 var(--nf);color:var(--ink3);letter-spacing:.05em}
.plate{position:relative;display:grid;grid-template-columns:72px minmax(0,1fr) auto;align-items:center;gap:14px;padding:14px 18px;min-height:104px;
  background:radial-gradient(120% 220% at 0% 50%,color-mix(in srgb,var(--tc) 38%,transparent) 0%,transparent 62%),linear-gradient(180deg,rgba(255,255,255,.07),rgba(255,255,255,.02)),#0C1016;
  border:1px solid rgba(255,255,255,.12);border-radius:14px;box-shadow:inset 0 1px 0 rgba(255,255,255,.12)}
.plate.r{grid-template-columns:auto minmax(0,1fr) 72px;text-align:right;
  background:radial-gradient(120% 220% at 100% 50%,color-mix(in srgb,var(--tc) 38%,transparent) 0%,transparent 62%),linear-gradient(180deg,rgba(255,255,255,.07),rgba(255,255,255,.02)),#0C1016}
.plate.r .lg{order:3}.plate.r .pl-tx{order:2}.plate.r .pl-sw{order:1}
.plate .lg{width:72px;height:72px;object-fit:contain}
.pl-ab{font:800 2.4rem/.95 var(--nf);letter-spacing:.03em}
.pl-ab small{font:700 1.05rem var(--f-body);color:var(--ink2);letter-spacing:0;margin-left:8px}
.pl-meta{margin-top:6px;display:flex;flex-wrap:wrap;gap:4px 14px;font-size:.88rem;color:var(--ink2)}
.plate.r .pl-meta{justify-content:flex-end}
.pl-meta b{font:700 1.15rem var(--nf);color:var(--ink);margin-left:4px;font-variant-numeric:tabular-nums}
.pl-need{margin-top:4px;font-size:.84rem;color:var(--ink3)}
.pl-need b{color:var(--ink2);font-weight:700}
.pl-sw{border:1px solid rgba(255,255,255,.22);background:rgba(0,0,0,.25);border-radius:999px;padding:8px 14px;font-weight:700;font-size:.88rem;cursor:pointer;white-space:nowrap}
.pl-sw:hover,.pl-sw[aria-expanded="true"]{background:#fff;color:#0A0D12;border-color:#fff}
.tpop{position:absolute;z-index:20;top:calc(100% + 8px);left:0;right:0;padding:12px;background:#0E1218;border:1px solid rgba(255,255,255,.18);border-radius:12px;box-shadow:0 18px 40px rgba(0,0,0,.55)}
.tpop-t{font-size:.84rem;color:var(--ink2);margin:0 2px 8px;text-align:left}
.tgrid{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px}
.tgrid button{display:flex;flex-direction:column;align-items:center;gap:3px;padding:8px 2px 6px;border:1px solid var(--ln);border-radius:8px;background:var(--c2);cursor:pointer;font:700 .9rem var(--nf);letter-spacing:.04em}
.tgrid button img{width:30px;height:30px;object-fit:contain}
.tgrid button:hover{border-color:#fff}
.tgrid button[aria-pressed="true"]{box-shadow:inset 0 0 0 2px #fff;border-color:#fff}
.tgrid button:disabled{opacity:.25;cursor:not-allowed}

/* 送出托盤 */
.slips{display:grid;grid-template-columns:minmax(0,1fr) 64px minmax(0,1fr);align-items:stretch}
.slips .arr{display:flex;align-items:center;justify-content:center;font:800 1.6rem var(--nf);color:var(--ink3)}
.slip{display:flex;flex-direction:column;gap:8px;padding:14px;background:var(--c1);border:1px solid var(--ln);border-top:3px solid var(--tc);border-radius:0 0 12px 12px;min-height:150px}
.slip-hd{display:flex;justify-content:space-between;align-items:center;gap:8px}
.slip-sum{font-size:.88rem;color:var(--ink2);white-space:nowrap}
.slip-sum b{font:700 1.15rem var(--nf);color:var(--ink);margin-left:3px}
.slot-empty{flex:1;display:flex;align-items:center;justify-content:center;text-align:center;border:1px dashed #2E3846;border-radius:10px;color:var(--ink3);font-size:.95rem;padding:18px;line-height:1.5}
.pc{position:relative;display:grid;grid-template-columns:58px minmax(0,1fr) 62px 62px 34px;align-items:center;gap:10px;padding:6px 8px 6px 6px;background:var(--c2);border:1px solid var(--ln);border-left:4px solid var(--tc);border-radius:8px;animation:pin .22s cubic-bezier(.2,.7,.2,1)}
@keyframes pin{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.pc .hs{width:58px;height:44px;border-radius:6px;overflow:hidden;background:color-mix(in srgb,var(--tc) 30%,#0C1016);display:flex;align-items:flex-end;justify-content:center}
.pc .hs img{width:60px;display:block}
.pc .hs.pk{align-items:center;font:800 .95rem var(--nf);color:#fff;letter-spacing:.04em}
.pc .nm{min-width:0}
.pc .nm b{display:block;font-weight:700;font-size:1rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pc .nm small{display:block;color:var(--ink2);font-size:.82rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pc .st{text-align:right;line-height:1.05}
.pc .st b{display:block;font:700 1.45rem var(--nf);font-variant-numeric:tabular-nums}
.pc .st small{font-size:.72rem;color:var(--ink3)}
.pc .x{width:30px;height:30px;border-radius:50%;border:1px solid var(--ln);background:none;color:var(--ink2);cursor:pointer;font-size:1.05rem;line-height:1}
.pc .x:hover{background:var(--bad);border-color:var(--bad);color:#fff}

/* 判定面板 */
.verdict{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;padding:18px 20px;background:var(--c1);border:1px solid var(--ln);border-radius:12px;position:relative;overflow:hidden}
.verdict::before{content:"";position:absolute;left:0;top:0;bottom:0;width:5px;background:var(--st)}
.verdict.ok{--st:var(--ok)}.verdict.bad{--st:var(--bad)}.verdict.idle{--st:#3A414C}
.v-top{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:24px;align-items:center}
.v-status b{display:block;font:900 2rem/1.1 var(--f-body);color:var(--st)}
.v-status small{display:block;margin-top:6px;color:var(--ink2);font-size:.95rem;line-height:1.5}
.v-fix{margin:8px 0 0;padding:0;list-style:none;display:flex;flex-direction:column;gap:4px}
.v-fix li{font-size:.92rem;line-height:1.45;padding-left:14px;position:relative}
.v-fix li::before{content:"";position:absolute;left:0;top:.55em;width:6px;height:6px;border-radius:50%;background:var(--bad)}
.tug-l{display:flex;justify-content:space-between;align-items:flex-end;gap:10px;margin-bottom:8px}
.tug-l .s{font-size:.86rem;color:var(--ink2)}
.tug-l .s b{display:block;font:800 2rem/1 var(--nf);color:var(--ink);font-variant-numeric:tabular-nums;margin-top:3px}
.tug-l .s.r{text-align:right}
.tug-call{text-align:center;font-weight:800;font-size:1.1rem;white-space:nowrap}
.tug-call small{display:block;font-size:.8rem;font-weight:500;color:var(--ink3);margin-top:2px}
.tug{position:relative;height:14px;border-radius:99px;overflow:hidden;background:#0A0D12;display:flex;box-shadow:inset 0 0 0 1px var(--ln)}
.tug i{display:block;height:100%;transition:width .35s cubic-bezier(.2,.7,.2,1)}
.tug::after{content:"";position:absolute;left:50%;top:-3px;bottom:-3px;width:2px;background:#fff;transform:translateX(-1px)}
.v-teams{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.vt{padding:12px 14px;background:var(--c2);border:1px solid var(--ln2);border-radius:10px}
.vt h4{margin:0 0 8px;display:flex;align-items:center;gap:10px;font-size:1rem}
.rl{display:flex;gap:10px;align-items:baseline;padding:4px 0;font-size:.92rem;line-height:1.45}
.rl .d{flex:none;width:9px;height:9px;border-radius:50%;background:var(--ok);transform:translateY(-1px)}
.rl.warn .d{background:var(--warn)}.rl.bad .d{background:var(--bad)}
.rl .k{flex:none;width:3.6em;color:var(--ink3)}
.rl.bad .tx{color:#FFD5D7}
.chg{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px;padding-top:10px;border-top:1px solid var(--ln2)}
.chg span{display:inline-flex;align-items:baseline;gap:5px;padding:3px 9px;border-radius:6px;background:#0E1218;font-size:.82rem;color:var(--ink2)}
.chg span b{font:700 1.02rem var(--nf);font-variant-numeric:tabular-nums;color:var(--ink3)}
.chg span b.up{color:var(--ok)}.chg span b.dn{color:var(--bad)}
.chg span.main{color:var(--ink)}
.idle-t{font-size:1.05rem;line-height:1.6;color:var(--ink2)}
.idle-t b{color:var(--ink)}
.idle-act{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}

/* 名單 */
.rosters{display:grid;grid-template-columns:1fr 1fr;gap:18px;align-items:start}
.ros{background:var(--c1);border:1px solid var(--ln);border-radius:12px;overflow:hidden}
.ros-hd{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:12px 14px;border-bottom:1px solid var(--ln)}
.seg{display:flex;gap:2px;padding:3px;border-radius:999px;background:rgba(255,255,255,.05)}
.seg button{border:0;background:none;border-radius:999px;padding:6px 14px;font-weight:700;font-size:.88rem;color:#7D8796;cursor:pointer;white-space:nowrap}
.seg button:hover{color:#fff}
.seg button[aria-pressed="true"]{color:#0A0D12;background:#fff}
.colh,.pr{display:grid;grid-template-columns:28px 50px minmax(0,1fr) 58px 76px 58px;align-items:center;gap:10px;padding:0 14px}
.colh{height:34px;font-size:.78rem;color:var(--ink3);font-weight:700;background:#0C1016;border-bottom:1px solid var(--ln)}
.colh .r,.pr .r{text-align:right}
.pr{width:100%;min-height:58px;border:0;border-bottom:1px solid var(--ln2);background:none;text-align:left;cursor:pointer;position:relative;transition:background-color .12s}
.pr:hover{background:rgba(255,255,255,.04)}
.pr.sel{background:color-mix(in srgb,var(--tc) 16%,transparent)}
.pr.sel::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--tc)}
.pr .ck{width:22px;height:22px;border-radius:6px;border:2px solid #3A4452;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:.9rem;line-height:1;color:#3A4452}
.pr:hover .ck{border-color:#fff;color:#fff}
.pr.sel .ck{background:#fff;border-color:#fff;color:#0A0D12}
.pr .hs{width:50px;height:38px;overflow:hidden;display:flex;align-items:flex-end;justify-content:center;border-radius:6px;background:#161C25}
.pr .hs img{width:52px;display:block}
.pr .hs.pk{align-items:center;font:800 .9rem var(--nf);color:var(--ink2);letter-spacing:.04em}
.pr .nm{min-width:0}
.pr .nm b{display:block;font-weight:700;font-size:1rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pr .nm small{display:block;color:var(--ink3);font-size:.8rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:1px}
.pr .ov{font:700 1.4rem var(--nf);text-align:right;font-variant-numeric:tabular-nums}
.pr .sal{text-align:right;font-size:.9rem;font-variant-numeric:tabular-nums;line-height:1.15}
.pr .sal small{display:block;color:var(--ink3);font-size:.75rem}
.pr .val{text-align:right;font:700 1.25rem var(--nf);font-variant-numeric:tabular-nums}
.pos{display:inline-block;min-width:24px;margin-right:6px;padding:1px 4px;border-radius:3px;background:rgba(255,255,255,.08);color:var(--ink2);font:700 .72rem/1.4 var(--nf);letter-spacing:.06em;text-align:center;vertical-align:1px}
.mob-seg{display:none}

/* 幫我找交易對象 */
.am{display:flex;flex-direction:column;gap:14px;padding:18px 20px;background:var(--c1);border:1px solid var(--ln);border-radius:12px}
.am-sub{color:var(--ink2);font-size:.92rem;margin-top:4px;font-weight:500}
.am-ctrl{display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center}
.am-ctrl .g{display:flex;align-items:center;gap:10px}
.am-ctrl .g>span{font-size:.86rem;color:var(--ink3);font-weight:700}
.tog{display:inline-flex;align-items:center;gap:8px;cursor:pointer;font-size:.9rem;color:var(--ink2);border:0;background:none;padding:0}
.tog i{width:38px;height:22px;border-radius:99px;background:#2A323E;position:relative;transition:background-color .15s}
.tog i::after{content:"";position:absolute;left:3px;top:3px;width:16px;height:16px;border-radius:50%;background:#fff;transition:transform .15s}
.tog[aria-pressed="true"] i{background:var(--ok)}
.tog[aria-pressed="true"] i::after{transform:translateX(16px)}
.am-msg{color:var(--ink2);font-size:.95rem}
.am-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:12px}
.mc{display:flex;flex-direction:column;gap:10px;padding:14px;background:var(--c2);border:1px solid var(--ln);border-radius:10px;transition:border-color .15s,transform .15s}
.mc:hover{border-color:#fff}
.mc-hd{display:flex;align-items:center;gap:10px}
.mc-hd img{width:34px;height:34px;object-fit:contain}
.mc-hd b{font-size:1.05rem;flex:1}
.mc-hd .rk{font:800 1.1rem var(--nf);color:var(--ink3)}
.fair{padding:3px 10px;border-radius:99px;font-size:.8rem;font-weight:700;white-space:nowrap;background:rgba(61,220,132,.12);color:var(--ok)}
.fair.mid{background:rgba(242,201,76,.12);color:var(--warn)}
.mc-pk{display:grid;grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr);gap:6px;align-items:start;padding:10px 12px;background:#0E1218;border-radius:8px;font-size:.88rem}
.mc-pk .c small{display:block;color:var(--ink3);font-size:.76rem;margin-bottom:3px}
.mc-pk .c div{line-height:1.45}
.mc-pk .c em{color:var(--ink3);font-size:.8rem}
.mc-pk .a{color:var(--ink3);text-align:center;font-weight:800;padding-top:16px}
.mc-ft{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:.85rem;color:var(--ink2)}

/* 底部判定列 */
.dock{position:fixed;left:0;right:0;bottom:0;z-index:40;padding:10px max(16px,env(safe-area-inset-right,0px)) calc(10px + env(safe-area-inset-bottom,0px)) max(16px,env(safe-area-inset-left,0px));
  background:rgba(8,10,14,.94);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border-top:1px solid rgba(255,255,255,.12);transform:translateY(110%);transition:transform .25s cubic-bezier(.2,.7,.2,1)}
.dock.on{transform:none}
.dock-in{max-width:1328px;margin:0 auto;display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:20px;align-items:center}
.dock .ds{display:flex;align-items:center;gap:10px;font-weight:800;font-size:1.05rem;white-space:nowrap}
.dock .ds i{width:12px;height:12px;border-radius:50%;background:var(--st)}
.dock.ok{--st:var(--ok)}.dock.bad{--st:var(--bad)}
.dock .dm{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:12px;align-items:center;font-size:.88rem;color:var(--ink2);min-width:0}
.dock .dm b{font:700 1.2rem var(--nf);color:var(--ink);margin-left:4px}
.dock .tug{height:10px}
.dock .dc{display:flex;gap:8px}

/* 30 隊總覽 */
.tbox{overflow:auto;background:var(--c1);border:1px solid var(--ln);border-radius:12px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;min-width:1080px}
thead th{background:#0C1016;color:var(--ink2);font-weight:700;font-size:.86rem;padding:12px 8px;text-align:right;cursor:pointer;user-select:none;white-space:nowrap;border-bottom:1px solid var(--ln);position:sticky;top:0;z-index:2}
thead th.l,td.l{text-align:left}
thead th:hover{color:#fff}
thead th.sorted{color:#fff;box-shadow:inset 0 -3px 0 #fff}
tbody td{padding:10px 8px;text-align:right;border-bottom:1px solid var(--ln2);white-space:nowrap;font:700 1.1rem var(--nf)}
tbody tr.trow{cursor:pointer}
tbody tr.trow:hover td{background:rgba(255,255,255,.04)}
tbody tr.open td{background:rgba(255,255,255,.05)}
td.tm{font-family:var(--f-body);font-size:1rem}
td.tm .tmw{display:flex;align-items:center;gap:10px}
td.tm img{width:30px;height:30px;object-fit:contain}
td.tm small{display:block;color:var(--ink3);font-weight:500;font-size:.8rem}
td.salc{font-family:var(--f-body);font-size:.9rem;font-weight:600}
td.salc small{display:block;font-size:.76rem;color:var(--ink3);font-weight:500}
td.needc{font-family:var(--f-body);font-size:.86rem;color:var(--ink2);font-weight:500}
.det{padding:14px 16px!important;white-space:normal!important;text-align:left!important;font-family:var(--f-body)!important;background:#0C1016!important}
.det-g{display:grid;grid-template-columns:1.2fr 1fr;gap:18px;margin-top:10px}
.li{display:flex;justify-content:space-between;gap:10px;align-items:center;padding:7px 0;border-bottom:1px solid var(--ln2);font-size:.92rem;font-weight:500}
.li small{color:var(--ink3);margin-left:6px}
.li b.n{font:700 1.1rem var(--nf)}
.hint{color:var(--ink2);font-size:.9rem;line-height:1.6}

/* 焦點交易 */
.ft{display:flex;flex-direction:column;gap:16px}
.ft-g{display:grid;grid-template-columns:minmax(0,1fr) 150px minmax(0,1fr);gap:16px;align-items:stretch}
.ft-side{display:flex;flex-direction:column;gap:8px;padding:14px;background:var(--c1);border:1px solid var(--ln);border-top:3px solid var(--tc);border-radius:0 0 12px 12px}
.ft-side .sh{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:4px}
.ft-mid{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:4px}
.ft-mid small{color:var(--ink3);font-size:.82rem}
.ft-mid b{font:800 2.6rem/1 var(--nf)}
.ft-mid span{font-weight:700;font-size:.95rem}
.pts{margin:0;padding:16px 20px;list-style:none;background:var(--c1);border:1px solid var(--ln);border-radius:12px;display:flex;flex-direction:column;gap:10px}
.pts li{display:grid;grid-template-columns:5em 1fr;gap:12px;font-size:.98rem;line-height:1.55}
.pts li b{color:var(--ink3);font-size:.88rem}
.how{border-top:1px solid var(--ln);padding-top:2px}
.how summary{cursor:pointer;list-style:none;padding:12px 0;font-weight:700;display:flex;gap:8px;align-items:center}
.how summary::-webkit-details-marker{display:none}
.how summary::before{content:"+";font:700 1.15rem/1 var(--nf);width:14px;text-align:center}
.how[open] summary::before{content:"–"}
.how p{margin:0 0 12px;color:var(--ink2);line-height:1.7;font-size:.92rem}

@media (max-width:980px){
  .v-top,.v-teams{grid-template-columns:1fr}
  .rosters{grid-template-columns:1fr}
  .rosters .ros:not(.act){display:none}
  .mob-seg{display:flex;align-self:center}
  .ft-g{grid-template-columns:1fr}
  .am-list{grid-template-columns:1fr}
  .dock-in{grid-template-columns:auto minmax(0,1fr)}
  .dock .dc{display:none}
}
@media (max-width:640px){
  h1{font-size:2.8rem}
  .hd{gap:10px}
  .subtabs{width:100%}
  .subtabs button{flex:1;padding:8px 6px;font-size:.92rem}
  .vs,.slips{grid-template-columns:minmax(0,1fr) 22px minmax(0,1fr)}
  .vs-mid,.slips .arr{font-size:1rem}
  .plate,.plate.r{grid-template-columns:1fr;text-align:center;justify-items:center;gap:6px;padding:12px 8px}
  .plate .lg,.plate.r .lg{order:0;width:48px;height:48px}
  .plate.r .pl-tx{order:1}.plate.r .pl-sw{order:2}
  .pl-ab{font-size:1.9rem}
  .pl-ab small{display:block;margin:2px 0 0!important;font-size:.9rem}
  .pl-meta,.plate.r .pl-meta{justify-content:center;font-size:.8rem}
  .pl-need{display:none}
  .pl-sw{padding:6px 12px;font-size:.82rem}
  .tpop{position:fixed;top:auto;bottom:0;left:0;right:0;border-radius:16px 16px 0 0;padding:14px 14px calc(14px + env(safe-area-inset-bottom,0px))}
  .tgrid{grid-template-columns:repeat(5,minmax(0,1fr))}
  .slip{padding:8px;min-height:120px}
  .slip-hd{flex-direction:column;align-items:flex-start;gap:4px}
  .pc{grid-template-columns:minmax(0,1fr) 26px;gap:6px;padding:8px}
  .pc .hs{display:none}
  .pc .st{display:none}
  .pc .nm small{white-space:normal}
  .pc .x{width:26px;height:26px}
  .slot-empty{font-size:.85rem;padding:10px}
  .verdict{padding:16px}
  .v-status b{font-size:1.6rem}
  .colh,.pr{grid-template-columns:22px minmax(0,1fr) 44px 60px 44px;gap:8px;padding:0 10px}
  .colh>span:nth-child(2),.pr .hs{display:none}
  .pr .nm b{white-space:normal;line-height:1.2;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
  .pc .nm b{white-space:normal;line-height:1.2;font-size:.95rem}
  .am-ctrl{flex-direction:column;align-items:stretch;gap:10px}
  .am-ctrl .g{flex-direction:column;align-items:flex-start;gap:6px;min-width:0}
  .am-ctrl .g>span{white-space:nowrap}
  .am,.am-ctrl,.am-ctrl .g{min-width:0;max-width:100%}
  .am-ctrl .g{align-items:stretch}
  .am-ctrl .seg{width:100%;overflow-x:auto;scrollbar-width:none}
  .am-ctrl .tog{align-self:flex-start}
  .am-ctrl .seg::-webkit-scrollbar{display:none}
  .pr .ov{font-size:1.25rem}
  .pr .val{font-size:1.1rem}
  .am{padding:16px}
  .am-list{grid-template-columns:1fr}
  .dock-in{gap:12px}
  .dock .dm{grid-template-columns:minmax(0,1fr);gap:4px}
  .dock .dm .s{display:none}
  .pts li{grid-template-columns:1fr;gap:2px}
  .banner .btn{width:100%}
}
@media (prefers-reduced-motion:reduce){.pc{animation:none}.tug i,.dock{transition:none}}
"""

BODY = """<div class="trroot"><div class="trw">
  <div class="hd">
    <h1>交易</h1>
    <div class="subtabs" role="tablist" aria-label="交易分頁">
      <button type="button" role="tab" data-sub="sim" aria-selected="true">交易機</button>
      <button type="button" role="tab" data-sub="teams" aria-selected="false">30 隊總覽</button>
      <button type="button" role="tab" data-sub="review" aria-selected="false">焦點交易</button>
    </div>
  </div>
  <div id="trBody"><div class="hint">載入中…</div></div>
</div><div class="dock" id="dock" aria-hidden="true"></div></div>"""

JS = r"""<script>(()=>{
const host=document.getElementById('tradeHost'),tpl=document.getElementById('tradeTpl');
if(!host||!tpl)return;
const root=host.attachShadow({mode:'open'});
root.appendChild(tpl.content.cloneNode(true));
const $=s=>root.querySelector(s),$$=s=>[...root.querySelectorAll(s)];

let D=null,loading=null,subTab='sim';
const st={
  teamA:'OKC', teamB:'NOP',
  tabA:'players', tabB:'players', mobSide:'A', picker:null,
  aPlayers:new Set(), aPicks:new Set(),
  bPlayers:new Set(), bPicks:new Set(),
  amPos:'AUTO', amNeed:'AUTO', amPicks:true, amResults:null,
  sortK:'ovr', sortDir:-1, openTeam:null,
};

const CDN='https://cdn.nba.com/';
const TID={ATL:1610612737,BKN:1610612751,BOS:1610612738,CHA:1610612766,CHI:1610612741,CLE:1610612739,DAL:1610612742,DEN:1610612743,DET:1610612765,GSW:1610612744,HOU:1610612745,IND:1610612754,LAC:1610612746,LAL:1610612747,MEM:1610612763,MIA:1610612748,MIL:1610612749,MIN:1610612750,NOP:1610612740,NYK:1610612752,OKC:1610612760,ORL:1610612753,PHI:1610612755,PHX:1610612756,POR:1610612757,SAC:1610612758,SAS:1610612759,TOR:1610612761,UTA:1610612762,WAS:1610612764};
// 隊色（和賽程頁同一套；深色隊改用提亮版，才看得出來）
const TC={ATL:'#E03A3E',BOS:'#1E9B4F',BKN:'#9AA0A6',CHA:'#00A3B8',CHI:'#CE1141',CLE:'#A8174F',DAL:'#1E73BE',DEN:'#2D5DA8',DET:'#C8102E',GSW:'#2F63C0',
  HOU:'#CE1141',IND:'#2A5CA8',LAC:'#C8102E',LAL:'#7A45B8',MEM:'#5D76A9',MIA:'#B5123F',MIL:'#1B8A45',MIN:'#2B6AA8',NOP:'#2D5A9A',NYK:'#006BB6',
  OKC:'#007AC1',ORL:'#0077C0',PHI:'#006BB6',PHX:'#E56020',POR:'#E03A3E',SAC:'#7A47B0',SAS:'#A5ACB2',TOR:'#CE1141',UTA:'#4B7BD0',WAS:'#E31837'};
const tc=a=>TC[a]||'#5D6B7D';
const logo=(a,cls='lg')=>TID[a]?`<img class="${cls}" alt="" loading="lazy" src="${CDN}logos/nba/${TID[a]}/primary/L/logo.svg" onerror="this.style.visibility='hidden'">`:'';
const head=id=>`<img alt="" src="${CDN}headshots/nba/latest/260x190/${id}.png" onerror="this.remove()">`;

const POS_ZH={G:'後衛',W:'側翼',B:'內線'};
const ATTR_ZH={outside:'外線',inside:'內線',handle:'持球',play:'組織',perim:'外防',rim:'護框',reb:'籃板'};
const CAP_ZH={'Cap Space':'低於薪資上限','Over Cap':'超過薪資上限','Tax':'超過奢侈稅線','1st Apron':'超過第一土豪線','2nd Apron':'超過第二土豪線'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmtM=v=>(v<0?'-':'')+'$'+(Math.abs(v)/1e6).toFixed(1)+'M';
const sgn=(v,d=1)=>(v>0?'+':v<0?'−':'±')+Math.abs(v).toFixed(d);
const tier=v=>v>=100?'t6':v>=90?'t4':v>=80?'t3':v>=70?'t2':'t1';
const f1=v=>(+v).toFixed(1);
const pkName=pk=>`${pk.year} ${pk.round===1?'首輪':'次輪'}`;
const pkSub=pk=>{const p=String(pk.prot||'').replace(/^via\s+/i,'原屬 ').replace(/\(via\s+([^)]+)\)/ig,'（原屬 $1）').replace(/Top-(\d+)\s*保護/ig,'前 $1 順位保護');return `預估第 ${Math.round(pk.projPick)} 順位${p?' · '+p:''}`;};

function getP(abbr,id){return (D.teams[abbr]?.players||[]).find(p=>p.id===id);}
function getPk(abbr,id){const pk=D.teams[abbr]?.picks;if(!pk)return null;return [...pk.firsts,...pk.seconds].find(x=>x.id===id);}
const sel=side=>{const a=side==='A'?st.teamA:st.teamB,P=side==='A'?st.aPlayers:st.bPlayers,K=side==='A'?st.aPicks:st.bPicks;
  return {abbr:a,p:[...P].map(id=>getP(a,id)).filter(Boolean),k:[...K].map(id=>getPk(a,id)).filter(Boolean)};};

/* 2026-27 薪資匹配＋人數＋連續兩年首輪規定 */
function maxIncomingAllowed(payroll, outSal, nOut, cba){
  if(outSal<=0) return Math.max(0, cba.cap - payroll);
  if(payroll >= cba.apron2) return outSal;          // 第二土豪線：只能收 100%
  if(payroll >= cba.apron1) return outSal;          // 第一土豪線：只能收 100%
  const capRoom = Math.max(0, cba.cap - (payroll - outSal));
  let matchMax;                                      // 一般超帽：≤7.5M → 200%+25 萬；7.5M～29M → +7.5M；>29M → 125%+25 萬
  if(outSal <= 7_500_000) matchMax = outSal * 2 + 250_000;
  else if(outSal <= 29_000_000) matchMax = outSal + 7_500_000;
  else matchMax = outSal * 1.25 + 250_000;
  const beforeApron1 = Math.max(outSal, cba.apron1 - (payroll - outSal));
  const effMatch = (payroll - outSal + matchMax > cba.apron1) ? Math.min(matchMax, Math.max(outSal, beforeApron1)) : matchMax;
  return Math.max(capRoom, effMatch);
}

function checkStepien(teamAbbr, outPickIds){
  const firsts = (D.teams[teamAbbr]?.picks?.firsts||[]).filter(p=>!outPickIds.has(p.id));
  const yrs = new Set(firsts.map(p=>p.year));
  for(let y=2027;y<=2032;y++){
    if(!yrs.has(y) && !yrs.has(y+1)) return {ok:false, msg:`${y}、${y+1} 連續兩年都沒有首輪籤，不能這樣送`};
  }
  return {ok:true, msg:'首輪籤沒有連續兩年空缺'};
}

function evaluateSide(abbr, outP, inP, outPk, inPk){
  const t = D.teams[abbr], cba = D.cba;
  const outSal = outP.reduce((s,p)=>s+p.sal,0);
  const inSal = inP.reduce((s,p)=>s+p.sal,0);
  const netSal = inSal - outSal;
  const postPay = t.payroll + netSal;
  const maxIn = maxIncomingAllowed(t.payroll, outSal, outP.length, cba);

  let salOk = inSal <= maxIn + 100_000, salMsg = '', salFix = '';
  if(t.payroll >= cba.apron2 && outP.length >= 2 && inP.some(p=>p.sal > Math.max(...outP.map(x=>x.sal)))){
    salOk = false;
    salMsg = '超過第二土豪線的球隊，不能把多份合約綁在一起換更高薪的人';
    salFix = `${abbr} 改成一換一，或換薪水較低的球員`;
  } else if(salOk){
    salMsg = inSal ? `收進 ${fmtM(inSal)}，上限 ${fmtM(maxIn)}，沒問題` : '沒有收進薪資';
  } else {
    const over = inSal - maxIn;
    salMsg = `收進 ${fmtM(inSal)}，超過上限 ${fmtM(maxIn)}（多了 ${fmtM(over)}）`;
    salFix = `${abbr} 再多送出約 ${fmtM(over)} 的年薪，或少拿一位球員`;
  }

  const postRoster = t.rosterCount - outP.length + inP.length;
  const rosOk = postRoster <= cba.maxRoster && postRoster >= 12;
  const rosWarn = rosOk && postRoster < cba.minRoster;
  const rosMsg = postRoster > cba.maxRoster ? `交易後 ${postRoster} 人，超過 ${cba.maxRoster} 人上限`
    : postRoster < 12 ? `交易後只剩 ${postRoster} 人，太少`
    : rosWarn ? `交易後 ${postRoster} 人，之後要再簽人補到 ${cba.minRoster} 人`
    : `交易後 ${postRoster} 人`;
  const rosFix = postRoster > cba.maxRoster ? `${abbr} 多送出 ${postRoster-cba.maxRoster} 人，或少拿 ${postRoster-cba.maxRoster} 人` : postRoster < 12 ? `${abbr} 少送幾個人` : '';

  const stp = outPk.some(x=>x.round===1) ? checkStepien(abbr, new Set(outPk.map(x=>x.id))) : {ok:true, msg:'沒有送出首輪籤'};

  // 交易後固定 240 分鐘 10 人輪替槽位重算總評與各項能力（與 build_trade_data.py 同源，消除辛普森悖論）
  const outIds = new Set(outP.map(p=>p.id));
  const nextPlist = [...t.players.filter(p=>!outIds.has(p.id)), ...inP].sort((a,b)=>b.ovr-a.ovr||b.mpg-a.mpg);
  const rot = nextPlist.filter(p=>p.mpg>=4).slice(0,10);
  const useRot = rot.length ? rot : nextPlist.slice(0,10);
  const rotW = D.rotWeights || [34,32,30,28,26,22,20,18,16,14];
  let tw = 0, wOvr = 0;
  for(let i=0;i<useRot.length;i++){ const w = rotW[i] || 10; tw += w; wOvr += useRot[i].ovr * w; }
  const nextOvr = wOvr / (tw || 1);
  const dAttrs = {};
  for(const k of Object.keys(t.attrs)){
    let wv = 0;
    for(let i=0;i<useRot.length;i++){ const w = rotW[i] || 10; wv += (useRot[i].attrs[k]||65) * w; }
    const nv = wv / (tw || 1);
    dAttrs[k] = +(nv - t.attrs[k]).toFixed(1);
  }

  const outTvP = outP.reduce((s,p)=>s+p.tv,0), outTvPk = outPk.reduce((s,x)=>s+x.tv,0);
  const inTvP = inP.reduce((s,p)=>s+p.tv,0), inTvPk = inPk.reduce((s,x)=>s+x.tv,0);
  return {
    abbr, outSal, inSal, netSal, postPay, maxIn,
    salOk, salMsg, salFix, rosOk, rosWarn, rosMsg, rosFix, postRoster,
    stpOk:stp.ok, stpMsg:stp.msg, stpFix: stp.ok?'':`${abbr} 換一支不同年份的首輪籤`,
    allOk: salOk && rosOk && stp.ok,
    dOvr: +(nextOvr - t.ovr).toFixed(1), dAttrs,
    outTv: +(outTvP + outTvPk).toFixed(1), inTv: +(inTvP + inTvPk).toFixed(1),
    inTvP: +inTvP.toFixed(1), inTvPk: +inTvPk.toFixed(1),
    netTv: +((inTvP + inTvPk) - (outTvP + outTvPk)).toFixed(1),
  };
}

/* 幫某隊挑 1～4 支合法選秀權（支援首輪＋次輪混搭，遵守 Stepien Rule）來補齊 gap TV */
function pickBundleForGap(abbr, gap, excludeIds){
  if(gap < 2.2) return [];
  const t = D.teams[abbr];
  if(!t?.picks) return [];
  const ex = new Set(excludeIds||[]);
  const r1 = t.picks.firsts.filter(x=>!ex.has(x.id)).sort((a,b)=>b.tv-a.tv);
  const r2 = t.picks.seconds.filter(x=>!ex.has(x.id)).sort((a,b)=>b.tv-a.tv);
  // 每個年份只留最具代表性的幾支加速組合搜尋
  const cand1 = r1.slice(0, 7);
  const cand2 = r2.slice(0, 6);
  const stpOk = chosen => {
    const fIds = chosen.filter(x=>x.round===1).map(x=>x.id);
    if(!fIds.length) return true;
    return checkStepien(abbr, new Set([...ex, ...fIds])).ok;
  };

  let best = [], bestErr = gap;
  const consider = arr => {
    const sum = arr.reduce((s,x)=>s+x.tv, 0);
    // 稍微偏好少支一點的乾淨組合（每多一支微罰 0.25）
    const err = Math.abs(gap - sum) + arr.length * 0.25;
    if(err < bestErr && stpOk(arr)){ bestErr = err; best = arr; }
  };

  // 1 支（首輪或次輪）
  for(const p of cand2) consider([p]);
  for(const p of cand1) consider([p]);

  // 2 支（2 次輪 / 1 首輪+1 次輪 / 2 首輪）
  for(let i=0;i<cand2.length;i++) for(let j=i+1;j<cand2.length;j++) consider([cand2[i], cand2[j]]);
  if(gap >= 9){
    for(const p1 of cand1) for(const p2 of cand2.slice(0,4)) consider([p1, p2]);
  }
  if(gap >= 16){
    for(let i=0;i<cand1.length;i++) for(let j=i+1;j<cand1.length;j++) consider([cand1[i], cand1[j]]);
  }

  // 3 支（大球星或中大差價：1 首輪+2 次輪 / 2 首輪+1 次輪 / 3 首輪）
  if(gap >= 15 && cand2.length >= 2){
    for(const p1 of cand1.slice(0,5)) consider([p1, cand2[0], cand2[1]]);
  }
  if(gap >= 24 && cand1.length >= 2){
    for(let i=0;i<Math.min(5,cand1.length);i++){
      for(let j=i+1;j<Math.min(5,cand1.length);j++){
        if(cand2.length) consider([cand1[i], cand1[j], cand2[0]]);
        if(cand2.length >= 2) consider([cand1[i], cand1[j], cand2[0], cand2[1]]);
        for(let k=j+1;k<Math.min(6,cand1.length);k++){
          consider([cand1[i], cand1[j], cand1[k]]);
          if(gap >= 42 && cand2.length) consider([cand1[i], cand1[j], cand1[k], cand2[0]]);
        }
      }
    }
  }
  return best;
}

/* 評估單隊做這筆交易的實質動機（用來過濾「雙輸／無意義互換」並顯示理由） */
function tradeMotives(abbr, ev, outP, inP, outPk, inPk){
  const t = D.teams[abbr], cba = D.cba;
  const tags = [];
  let score = 0;

  // 1. 戰力升級
  if(ev.dOvr >= 0.3){
    score += Math.min(28, ev.dOvr * 9);
    tags.push(`總評 ${sgn(ev.dOvr)}`);
  }

  // 2. 補強短板屬性（需在總評不掉太多的前提下）
  const needHits = (t.needs?.attrs||[]).filter(k=>(ev.dAttrs[k]||0) >= 1.2);
  if(needHits.length && ev.dOvr >= -0.2){
    const gain = needHits.reduce((s,k)=>s+(ev.dAttrs[k]||0), 0);
    score += Math.min(14, gain * 2.5);
    tags.push('補' + needHits.map(k=>ATTR_ZH[k]).join('、'));
  }

  // 3. 省薪／降土豪線／避稅
  const taxPressure = t.payroll >= cba.apron2 ? 1.6 : t.payroll >= cba.apron1 ? 1.35 : t.payroll >= cba.tax ? 1.15 : 0.7;
  if(ev.netSal <= -4_000_000){
    const savedM = (-ev.netSal) / 1e6;
    const dropApron2 = t.payroll >= cba.apron2 && ev.postPay < cba.apron2;
    const dropApron1 = t.payroll >= cba.apron1 && ev.postPay < cba.apron1;
    const dropTax = t.payroll >= cba.tax && ev.postPay < cba.tax;
    score += Math.min(22, savedM * 0.75 * taxPressure + (dropApron2?10:dropApron1?7:dropTax?5:0));
    tags.push(dropApron2 ? `脫離二線 省${fmtM(-ev.netSal)}` : dropApron1 ? `脫離一線 省${fmtM(-ev.netSal)}` : `省薪 ${fmtM(-ev.netSal)}`);
  }

  // 4. 淨收選秀權（含首輪／次輪）
  const netPkTv = inPk.reduce((s,x)=>s+x.tv,0) - outPk.reduce((s,x)=>s+x.tv,0);
  if(netPkTv >= 3.5){
    const inR1 = inPk.filter(x=>x.round===1).length, inR2 = inPk.filter(x=>x.round===2).length;
    const rebuildMult = (t.predWins||41) < 38 ? 1.25 : 1.0;
    score += Math.min(26, netPkTv * 0.75 * rebuildMult);
    const pkTxt = [inR1?`${inR1}首輪`:'', inR2?`${inR2}次輪`:''].filter(Boolean).join('+');
    tags.push(pkTxt ? `收 ${pkTxt}` : `收選秀權 +${f1(netPkTv)}`);
  }

  // 5. 陣容年輕化（換回明顯更年輕且有輪替實力的主力）
  const outCore = outP.filter(p=>p.ovr>=66), inCore = inP.filter(p=>p.ovr>=66);
  if(outCore.length && inCore.length){
    const outAge = outCore.reduce((s,p)=>s+p.age,0)/outCore.length;
    const inAge = inCore.reduce((s,p)=>s+p.age,0)/inCore.length;
    if(outAge - inAge >= 2.5 && inCore.some(p=>p.age <= 25.5 && p.ovr >= 70)){
      score += Math.min(14, (outAge - inAge) * 2.0);
      tags.push('年輕化');
    }
  }

  // 6. 甩掉多年負資產大合約
  const outBad = outP.reduce((s,p)=>s + (p.yrs>=2 && (p.tvBreak?.contract||0) <= -6 ? -(p.tvBreak.contract) : 0), 0);
  const inBad = inP.reduce((s,p)=>s + (p.yrs>=2 && (p.tvBreak?.contract||0) <= -6 ? -(p.tvBreak.contract) : 0), 0);
  if(outBad - inBad >= 6 && !tags.some(x=>x.includes('省'))){
    score += Math.min(12, (outBad - inBad) * 0.6);
    tags.push('清長約');
  }

  return {score, tags: tags.slice(0,2)};
}

/* 自動配對：給定 A 送出的球員／選秀權，掃描其餘 29 隊合法、雙贏、支援多換多與首／次輪補差價的方案 */
function runAutoMatch(){
  const aAbbr = st.teamA, tA = D.teams[aAbbr], cba = D.cba;
  const aBaseP = [...st.aPlayers].map(id=>getP(aAbbr,id)).filter(Boolean);
  const aOutPk = [...st.aPicks].map(id=>getPk(aAbbr,id)).filter(Boolean);
  if(!aBaseP.length && !aOutPk.length){
    st.amResults = {error:`先在 ${aAbbr} 名單點選想送出的球員，再按「開始配對」。`, items:[]};
    render(); return;
  }
  const hardPos = (st.amPos==='G' || st.amPos==='W' || st.amPos==='B') ? st.amPos : null;
  const prefPos = st.amPos==='AUTO' ? (tA.needs?.pos || 'W') : st.amPos;
  const targetNeeds = st.amNeed==='AUTO' ? (tA.needs?.attrs || ['outside','reb']) : [st.amNeed];
  const baseSal = aBaseP.reduce((s,p)=>s+p.sal, 0);

  // A 隊可自動加掛的邊緣配薪／清格子球員（多換多用：非使用者勾選、TV 較低，最多挑 4 人）
  const aFillers = tA.players
    .filter(p=>!st.aPlayers.has(p.id) && p.tv < 14 && p.ovr < 75)
    .sort((a,b)=>(a.tv - b.tv) || (a.sal - b.sal))
    .slice(0, 5);
  const aFillersBySal = [...aFillers].sort((a,b)=>b.sal - a.sal);

  const cands = [];
  const seenKey = new Set();

  for(const bAbbr of Object.keys(D.teams)){
    if(bAbbr === aAbbr) continue;
    const tB = D.teams[bAbbr];
    const bAll = tB.players.filter(p=>p.sal > 0);
    // B 隊主體候選（有一定戰力或較高薪可組包）
    const bPool = bAll
      .filter(p=>p.ovr >= 64 || p.mpg >= 10 || p.sal >= 10_000_000)
      .sort((a,b)=>b.tv - a.tv || b.sal - a.sal)
      .slice(0, 11);

    // 產生 B 隊 1 人 / 2 人 / 3 人包裹（多換多＋球星打包）
    const bBundles = [];
    // 1 人包
    for(const p of bPool){
      if(hardPos && p.pg !== hardPos) continue;
      bBundles.push([p]);
    }
    // 2 人包（主力+主力、主力+配薪）
    for(let i=0;i<bPool.length;i++){
      for(let j=i+1;j<bPool.length;j++){
        const p1 = bPool[i], p2 = bPool[j];
        if(hardPos && p1.pg !== hardPos && p2.pg !== hardPos) continue;
        const s2 = p1.sal + p2.sal;
        // 粗略薪資剪枝，避免無效組合
        if(baseSal >= 15_000_000 && s2 < baseSal * 0.55) continue;
        if(baseSal > 0 && s2 > Math.max(baseSal * 1.45 + 12_000_000, 65_000_000)) continue;
        bBundles.push([p1, p2]);
      }
    }
    // 3 人包（針對高薪球員 >= $24M 或 1-2 人難湊薪資的情況）
    if(baseSal >= 24_000_000){
      const bBySal = [...bPool].sort((a,b)=>b.sal - a.sal).slice(0, 9);
      let cnt3 = 0;
      for(let i=0;i<bBySal.length && cnt3<45;i++){
        for(let j=i+1;j<bBySal.length && cnt3<45;j++){
          for(let k=j+1;k<bBySal.length && cnt3<45;k++){
            const arr = [bBySal[i], bBySal[j], bBySal[k]];
            if(hardPos && !arr.some(x=>x.pg===hardPos)) continue;
            const s3 = arr[0].sal + arr[1].sal + arr[2].sal;
            if(s3 < baseSal * 0.68 || s3 > baseSal * 1.28 + 10_000_000) continue;
            bBundles.push(arr);
            cnt3++;
          }
        }
      }
    }

    for(const bOutP of bBundles){
      let aOutP = [...aBaseP], extraAP = [], bOutPk = [], extraAPk = [];
      let evA = evaluateSide(aAbbr, aOutP, bOutP, aOutPk, bOutPk);
      let evB = evaluateSide(bAbbr, bOutP, aOutP, bOutPk, aOutPk);

      // 多換多自動配平：A 超出人數上限（清格子）或薪資差一點（補配薪）
      if(!evA.allOk || !evB.allOk){
        // 情況 1：A 因為換進多人而超過 15 人 → 自動搭低價值邊緣球員變成 2v2 / 2v3 / 3v3
        if(!evA.rosOk && evA.postRoster > cba.maxRoster){
          const needDrop = evA.postRoster - cba.maxRoster;
          if(needDrop <= 2 && aFillers.length >= needDrop){
            // 優先挑不破壞薪資合規的邊緣人（先試低薪，若 B 也缺薪資則試高薪）
            const src = !evA.salOk ? aFillersBySal : aFillers;
            extraAP = src.slice(0, needDrop);
            aOutP = [...aBaseP, ...extraAP];
            evA = evaluateSide(aAbbr, aOutP, bOutP, aOutPk, bOutPk);
            evB = evaluateSide(bAbbr, bOutP, aOutP, bOutPk, aOutPk);
          }
        }
        // 情況 2：A 薪資收進略超上限（且非第二土豪線限制）→ 試加 1 名 A 配薪球員（多換多）
        if(!evA.salOk && tA.payroll < cba.apron2 && extraAP.length === 0){
          const needSal = evA.inSal - evA.maxIn;
          const add = aFillersBySal.find(q=>q.sal >= needSal * 0.72);
          if(add){
            extraAP = [add];
            aOutP = [...aBaseP, add];
            evA = evaluateSide(aAbbr, aOutP, bOutP, aOutPk, bOutPk);
            evB = evaluateSide(bAbbr, bOutP, aOutP, bOutPk, aOutPk);
          }
        }
        if(!evA.allOk || !evB.allOk) continue;
      }

      // 選秀權補差價（支援首輪＋次輪多支組合）
      let diff = evA.inTv - evA.outTv;   // >0：B 送得多，A 補籤；<0：A 送得多，B 補籤
      if(st.amPicks && Math.abs(diff) >= 2.2){
        if(diff > 0){
          const bundle = pickBundleForGap(aAbbr, diff, st.aPicks);
          if(bundle.length){
            extraAPk = bundle;
            evA = evaluateSide(aAbbr, aOutP, bOutP, [...aOutPk, ...extraAPk], bOutPk);
            evB = evaluateSide(bAbbr, bOutP, aOutP, bOutPk, [...aOutPk, ...extraAPk]);
            diff = evA.inTv - evA.outTv;
          }
        } else {
          const bundle = pickBundleForGap(bAbbr, -diff, []);
          if(bundle.length){
            bOutPk = bundle;
            evA = evaluateSide(aAbbr, aOutP, bOutP, aOutPk, bOutPk);
            evB = evaluateSide(bAbbr, bOutP, aOutP, bOutPk, aOutPk);
            diff = evA.inTv - evA.outTv;
          }
        }
      }
      if(!evA.allOk || !evB.allOk) continue;

      const absDiff = Math.abs(diff);
      // 價差上限：一般交易 <= 11，大球星多換多可放寬至 14
      const maxGap = baseSal >= 35_000_000 ? 14 : 11;
      if(absDiff > maxGap) continue;

      // 雙贏動機檢核：過濾「兩邊都變弱、也沒省錢、也沒拿選秀權」的雙輸交易
      const allAPk = [...aOutPk, ...extraAPk];
      const motA = tradeMotives(aAbbr, evA, aOutP, bOutP, allAPk, bOutPk);
      const motB = tradeMotives(bAbbr, evB, bOutP, aOutP, bOutPk, allAPk);
      if(motA.score <= 0 || motB.score <= 0) continue;
      // 額外硬防線：若兩邊 OVR 都沒升且都沒省到顯著薪資也沒淨拿選秀權，淘汰
      const anyOvrUp = evA.dOvr >= 0.3 || evB.dOvr >= 0.3;
      const anyCapSave = evA.netSal <= -4_000_000 || evB.netSal <= -4_000_000;
      const netPkMove = Math.abs(bOutPk.reduce((s,x)=>s+x.tv,0) - allAPk.reduce((s,x)=>s+x.tv,0));
      if(!anyOvrUp && !anyCapSave && netPkMove < 4.0) continue;

      // 綜合評分：價值公平 + 雙贏最低邊（避免單邊被坑） + 需求補強 + 位置加分
      const mainB = [...bOutP].sort((a,b)=>b.ovr - a.ovr)[0];
      const needScore = targetNeeds.reduce((s,k)=>s + (evA.dAttrs[k]||0) * 2.5, 0);
      const posBonus = (prefPos && prefPos!=='ALL' && bOutP.some(p=>p.pg===prefPos)) ? 4 : 0;
      const winWin = Math.min(motA.score, motB.score) * 2.4 + (motA.score + motB.score) * 0.7;
      const complexityPen = Math.max(0, bOutP.length + extraAP.length - 2) * 1.5;
      const score = 100 - absDiff * 4.2 + winWin + needScore + posBonus - complexityPen;

      const key = `${bAbbr}:${bOutP.map(x=>x.id).sort().join(',')}:${extraAP.map(x=>x.id).sort().join(',')}`;
      if(seenKey.has(key)) continue;
      seenKey.add(key);

      cands.push({
        bAbbr, p: mainB, bOutP, bOutPk, extraAP, extraAPk, evA, evB, diff, score,
        motA, motB,
        matchedNeeds: targetNeeds.filter(k=>(evA.dAttrs[k]||0) >= 0.8),
      });
    }
  }
  cands.sort((a,b)=>b.score - a.score);
  const seen = {}, top = [];
  // 先每隊挑 1 筆最佳方案（最大化對手球隊多樣性），若不足 10 筆再補同隊第 2 筆
  for(const c of cands){
    if(!seen[c.bAbbr]){ seen[c.bAbbr] = 1; top.push(c); if(top.length >= 12) break; }
  }
  if(top.length < 10){
    const used = new Set(top);
    for(const c of cands){
      if(used.has(c) || (seen[c.bAbbr]||0) >= 2) continue;
      seen[c.bAbbr] = (seen[c.bAbbr]||0) + 1;
      top.push(c);
      if(top.length >= 12) break;
    }
  }
  st.amResults = {error: top.length ? null : '找不到合規且雙方都有動機的方案。打開「用選秀權補差價」，或把位置改成「不限」再試。',
    targetPos: prefPos, targetNeeds, items: top};
  render();
  root.getElementById('am')?.scrollIntoView({behavior:'smooth',block:'start'});
}

/* 焦點交易已經生效：資料裡的名單、薪資、選秀權都是交易後的。帶入交易機時把兩隊倒回交易前（只在這次瀏覽、可「回到現在」） */
let snap = null;
function rewind(){
  if(snap) return;
  const ft = D.featuredTrade, A = D.teams[ft.teamA], B = D.teams[ft.teamB];
  snap = {A: structuredClone(A), B: structuredClone(B)};
  const move = (id, from, to) => { const i = from.players.findIndex(p=>p.id===id); if(i<0) return;
    const [p] = from.players.splice(i,1); to.players.push(p); from.payroll -= p.sal; to.payroll += p.sal; from.rosterCount--; to.rosterCount++; };
  for(const id of ft.aOutPlayers) move(id, B, A);
  for(const id of ft.bOutPlayers) move(id, A, B);
  for(const pk of [...(ft.bOutPicks||[])]){
    const key = pk.round===1 ? 'firsts' : 'seconds';
    A.picks[key] = A.picks[key].filter(x=>x.id!==pk.id);
    if(!B.picks[key].some(x=>x.id===pk.id)) B.picks[key].push(pk);
  }
  for(const t of [A,B]){
    t.players.sort((a,b)=>b.ovr-a.ovr);
    for(const k of ['firsts','seconds']) t.picks[k].sort((a,b)=>a.year-b.year||b.tv-a.tv);
    t.picks.firstCount = t.picks.firsts.length; t.picks.secondCount = t.picks.seconds.length;
    const e = evaluateSide(t.abbr, [], [], [], []);   // 交易前的球隊總評與能力（同一套輪替算法）
    t.ovr = +(t.ovr + e.dOvr).toFixed(1); for(const k in e.dAttrs) t.attrs[k] = +(t.attrs[k] + e.dAttrs[k]).toFixed(1);
  }
}
function unrewind(){
  if(!snap) return;
  const ft = D.featuredTrade; D.teams[ft.teamA] = snap.A; D.teams[ft.teamB] = snap.B; snap = null;
  st.aPlayers.clear(); st.aPicks.clear(); st.bPlayers.clear(); st.bPicks.clear(); st.amResults = null;
}
function loadFeatured(){
  const ft = D.featuredTrade;
  rewind();
  st.teamA = ft.teamA; st.teamB = ft.teamB;
  st.aPlayers = new Set(ft.aOutPlayers); st.aPicks = new Set((ft.aOutPicks||[]).map(x=>x.id||x));
  st.bPlayers = new Set(ft.bOutPlayers); st.bPicks = new Set((ft.bOutPicks||[]).map(x=>x.id));
  subTab = 'sim'; st.amResults = null; st.picker = null;
  render(); toTop();
}

function loadCasonExample(){
  unrewind();
  st.teamA = 'OKC';
  const cw = (D.teams.OKC?.players||[]).find(p=>p.name.toLowerCase().includes('cason wallace'));
  st.aPlayers = new Set(cw ? [cw.id] : []); st.aPicks = new Set();
  st.bPlayers = new Set(); st.bPicks = new Set();
  st.amPos = 'W'; st.amNeed = 'AUTO'; st.amPicks = true; st.picker = null;
  subTab = 'sim';
  runAutoMatch();
}
function toTop(){ const h=$('.hd'); if(h&&h.getBoundingClientRect().top<0) h.scrollIntoView({behavior:'smooth',block:'start'}); }

/* ---------- 交易機 ---------- */
function plate(side){
  const abbr = side==='A'?st.teamA:st.teamB, t = D.teams[abbr], other = side==='A'?st.teamB:st.teamA;
  const open = st.picker===side;
  const pop = open ? `<div class="tpop" role="dialog" aria-label="選擇球隊"><div class="tpop-t">選一支球隊</div><div class="tgrid">${
    Object.keys(D.teams).sort().map(k=>`<button type="button" data-set-team="${side}:${k}" aria-pressed="${k===abbr}"${k===other?' disabled':''}>${logo(k,'')}${k}</button>`).join('')
  }</div></div>` : '';
  return `<div class="plate${side==='B'?' r':''}" style="--tc:${tc(abbr)}">
    ${logo(abbr)}
    <div class="pl-tx">
      <div class="pl-ab">${abbr}<small>${esc(t.zh)} ${t.w}-${t.l}</small></div>
      <div class="pl-meta"><span>總評<b class="${tier(t.ovr)}">${f1(t.ovr)}</b></span><span>總薪資<b>${fmtM(t.payroll)}</b></span><span>${CAP_ZH[t.capTier]||esc(t.capTier)}</span></div>
      <div class="pl-need">最缺 <b>${t.needs.attrs.map(k=>ATTR_ZH[k]).join('、')}</b>　位置最弱 <b>${POS_ZH[t.needs.pos]}</b></div>
    </div>
    <button type="button" class="pl-sw" data-picker="${side}" aria-expanded="${open}">換隊 ▾</button>
    ${pop}
  </div>`;
}

function slip(side){
  const s = sel(side), col = tc(s.abbr);
  const sal = s.p.reduce((a,p)=>a+p.sal,0), tv = s.p.reduce((a,p)=>a+p.tv,0)+s.k.reduce((a,x)=>a+x.tv,0);
  const cards = [
    ...s.p.map(p=>`<div class="pc" style="--tc:${col}">
      <span class="hs">${head(p.id)}</span>
      <span class="nm"><b>${esc(p.name)}</b><small><span class="pos">${p.pos}</span>${fmtM(p.sal)} · 剩 ${p.yrs} 年</small></span>
      <span class="st"><b class="${tier(p.ovr)}">${f1(p.ovr)}</b><small>總評</small></span>
      <span class="st"><b>${f1(p.tv)}</b><small>價值</small></span>
      <button type="button" class="x" data-rm-p="${side}:${p.id}" aria-label="移除 ${esc(p.name)}">×</button>
    </div>`),
    ...s.k.map(pk=>`<div class="pc" style="--tc:${col}">
      <span class="hs pk">${pk.year}</span>
      <span class="nm"><b>${pkName(pk)}</b><small>${esc(pkSub(pk))}</small></span>
      <span class="st"><b class="mu">—</b><small>總評</small></span>
      <span class="st"><b>${f1(pk.tv)}</b><small>價值</small></span>
      <button type="button" class="x" data-rm-pk="${side}:${pk.id}" aria-label="移除 ${pkName(pk)}">×</button>
    </div>`)];
  return `<div class="slip" style="--tc:${col}">
    <div class="slip-hd"><span class="kick tc">${s.abbr} 送出</span><span class="slip-sum">年薪<b>${fmtM(sal)}</b>　價值<b>${f1(tv)}</b></span></div>
    ${cards.length ? cards.join('') : `<div class="slot-empty">從下方 ${s.abbr} 名單點球員或選秀權</div>`}
  </div>`;
}

function evalBoth(){
  const A = sel('A'), B = sel('B');
  if(!(A.p.length+A.k.length+B.p.length+B.k.length)) return null;
  const evA = evaluateSide(st.teamA, A.p, B.p, A.k, B.k), evB = evaluateSide(st.teamB, B.p, A.p, B.k, A.k);
  const diff = evA.netTv;   // >0：A 賺
  const tot = Math.max(1, Math.max(0,evA.inTv) + Math.max(0,evB.inTv));
  const share = Math.max(4, Math.min(96, Math.max(0,evA.inTv)/tot*100));
  const call = Math.abs(diff) <= 5 ? '差不多公平' : diff > 0 ? `${st.teamA} 多賺 ${f1(diff)}` : `${st.teamB} 多賺 ${f1(-diff)}`;
  const fixes = [evA,evB].flatMap(e=>[e.salFix,e.rosFix,e.stpFix]).filter(Boolean);
  return {evA, evB, ok: evA.allOk && evB.allOk, diff, share, call, fixes};
}
const tugHtml = r => `<div class="tug" role="img" aria-label="${esc(r.call)}"><i style="width:${r.share}%;background:${tc(st.teamA)}"></i><i style="width:${100-r.share}%;background:${tc(st.teamB)}"></i></div>`;

function verdict(){
  const r = evalBoth();
  if(!r) return `<section class="verdict idle">
    <div class="idle-t"><b>怎麼玩：</b>在下面兩隊名單各點想送出的球員或選秀權，這裡會馬上告訴你<b>能不能成交</b>、<b>誰比較賺</b>，不能成交時會告訴你怎麼改。</div>
    <div class="idle-act"><button type="button" class="btn sm" data-act="load-feat">看本週大交易</button><button type="button" class="btn sm" data-act="load-cason">OKC 送出 Cason Wallace，幫我找對象</button></div>
  </section>`;
  const {evA, evB} = r;
  const rule = (k,ok,warn,msg) => `<div class="rl${ok?(warn?' warn':''):' bad'}"><span class="d"></span><span class="k">${k}</span><span class="tx">${esc(msg)}</span></div>`;
  const team = ev => {
    const t = D.teams[ev.abbr];
    const ch = Object.entries(ev.dAttrs).filter(([,v])=>Math.abs(v)>=0.3).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]))
      .map(([k,v])=>`<span>${ATTR_ZH[k]}<b class="${v>0?'up':'dn'}">${sgn(v)}</b></span>`).join('');
    return `<div class="vt">
      <h4>${logo(ev.abbr,'')}<span>${ev.abbr} ${esc(t.zh)}</span></h4>
      ${rule('薪資',ev.salOk,false,ev.salMsg)}
      ${rule('人數',ev.rosOk,ev.rosWarn,ev.rosMsg)}
      ${rule('選秀權',ev.stpOk,false,ev.stpMsg)}
      <div class="chg"><span class="main">球隊總評<b class="${ev.dOvr>0?'up':ev.dOvr<0?'dn':''}">${sgn(ev.dOvr)}</b></span>${ch||'<span>能力幾乎不變</span>'}
        <span>總薪資<b>${fmtM(ev.postPay)}</b></span></div>
    </div>`;
  };
  return `<section class="verdict ${r.ok?'ok':'bad'}" id="verdict">
    <div class="v-top">
      <div class="v-status">
        <b>${r.ok?'可以成交':'還不能成交'}</b>
        ${r.ok?'<small>兩隊的薪資、人數、選秀權都符合規定。</small>':`<small>要改這些地方：</small><ul class="v-fix">${r.fixes.map(f=>`<li>${esc(f)}</li>`).join('')}</ul>`}
      </div>
      <div>
        <div class="tug-l">
          <span class="s">${st.teamA} 拿到的價值<b>${f1(evA.inTv)}</b></span>
          <span class="tug-call">${esc(r.call)}<small>價值差 ${f1(Math.abs(r.diff))}</small></span>
          <span class="s r">${st.teamB} 拿到的價值<b>${f1(evB.inTv)}</b></span>
        </div>
        ${tugHtml(r)}
      </div>
    </div>
    <div class="v-teams">${team(evA)}${team(evB)}</div>
  </section>`;
}

function dock(){
  const d = $('#dock'); if(!d) return;
  const r = subTab==='sim' && D ? evalBoth() : null;
  d.classList.toggle('on', !!r); d.setAttribute('aria-hidden', String(!r));
  if(!r){ d.innerHTML=''; return; }
  d.className = 'dock on ' + (r.ok?'ok':'bad');
  d.innerHTML = `<div class="dock-in">
    <span class="ds"><i></i>${r.ok?'可以成交':'還不能成交'}</span>
    <div class="dm"><span class="s">${st.teamA}<b>${f1(r.evA.inTv)}</b></span>${tugHtml(r)}<span class="s">${st.teamB}<b>${f1(r.evB.inTv)}</b></span></div>
    <span class="dc"><button type="button" class="btn sm ghost" data-act="to-verdict">看細節</button><button type="button" class="btn sm ghost" data-act="clear-all">清空</button></span>
  </div>`;
}

function roster(side){
  const abbr = side==='A'?st.teamA:st.teamB, t = D.teams[abbr], tab = side==='A'?st.tabA:st.tabB;
  const P = side==='A'?st.aPlayers:st.bPlayers, K = side==='A'?st.aPicks:st.bPicks, col = tc(abbr);
  let rows;
  if(tab==='players'){
    rows = `<div class="colh"><span></span><span></span><span>球員</span><span class="r">總評</span><span class="r">年薪</span><span class="r">價值</span></div>` +
      t.players.map(p=>{
        const on = P.has(p.id), b = p.tvBreak||{};
        const tip = `價值 ${f1(p.tv)} ＝ 實力 ${b.talent} ${sgn(b.age||0)}（年齡）${sgn(b.contract||0)}（合約，合理年薪約 $${b.fairM}M）`;
        return `<button type="button" class="pr${on?' sel':''}" style="--tc:${col}" data-tog-p="${side}:${p.id}" aria-pressed="${on}" title="${esc(tip)}">
          <span class="ck">${on?'✓':'+'}</span><span class="hs">${head(p.id)}</span>
          <span class="nm"><b>${esc(p.name)}</b><small><span class="pos">${p.pos}</span>${Math.floor(p.age)} 歲 · 每場 ${f1(p.mpg)} 分鐘</small></span>
          <span class="ov ${tier(p.ovr)}">${f1(p.ovr)}</span>
          <span class="sal">${fmtM(p.sal)}<small>剩 ${p.yrs} 年${p.salEst?'（估）':''}</small></span>
          <span class="val${p.tv<0?' dn':''}">${f1(p.tv)}</span>
        </button>`;}).join('');
  } else {
    const all = [...t.picks.firsts, ...t.picks.seconds];
    rows = `<div class="colh"><span></span><span></span><span>選秀權</span><span class="r"></span><span class="r"></span><span class="r">價值</span></div>` +
      (all.map(pk=>{
        const on = K.has(pk.id);
        return `<button type="button" class="pr${on?' sel':''}" style="--tc:${col}" data-tog-pk="${side}:${pk.id}" aria-pressed="${on}">
          <span class="ck">${on?'✓':'+'}</span><span class="hs pk">${pk.round===1?'R1':'R2'}</span>
          <span class="nm"><b>${pkName(pk)}</b><small>${esc(pkSub(pk))}</small></span>
          <span></span><span></span><span class="val">${f1(pk.tv)}</span>
        </button>`;}).join('') || '<div class="hint" style="padding:16px">沒有可交易的選秀權</div>');
  }
  const act = st.mobSide===side;
  return `<div class="ros${act?' act':''}">
    <div class="ros-hd"><span class="kick tc" style="--tc:${col}">${abbr} 名單</span>
      <div class="seg"><button type="button" data-atab="${side}:players" aria-pressed="${tab==='players'}">球員 ${t.players.length}</button><button type="button" data-atab="${side}:picks" aria-pressed="${tab==='picks'}">選秀權 ${t.picks.firstCount+t.picks.secondCount}</button></div>
    </div>
    ${rows}
  </div>`;
}

function autoMatch(){
  const tA = D.teams[st.teamA];
  const pill = (k,v,label) => `<button type="button" data-am="${k}:${v}" aria-pressed="${(k==='pos'?st.amPos:st.amNeed)===v}">${label}</button>`;
  const res = st.amResults;
  const A = sel('A');
  let body = '';
  if(res && res.error) body = `<div class="am-msg">${esc(res.error)}</div>`;
  else if(res) body = `<div class="am-msg">找到 <b>${res.items.length}</b> 個合規、雙方都有動機的方案：</div><div class="am-list">${res.items.map((c,i)=>{
      const fair = Math.abs(c.diff)<=4;
      const aAllP = [...A.p, ...(c.extraAP||[])];
      const aSide = [...aAllP.map(p=>`<div>${esc(p.name)} <em>${f1(p.ovr)} · ${fmtM(p.sal)}</em></div>`), ...[...A.k, ...c.extraAPk].map(pk=>`<div>${pkName(pk)} <em>原屬 ${esc(pk.orig)}</em></div>`)].join('');
      const bSide = [...c.bOutP.map(p=>`<div>${esc(p.name)} <em>${f1(p.ovr)} · ${fmtM(p.sal)}</em></div>`), ...c.bOutPk.map(pk=>`<div>${pkName(pk)} <em>原屬 ${esc(pk.orig)}</em></div>`)].join('');
      const rA = (c.motA?.tags||[]).join('、') || `總評 ${sgn(c.evA.dOvr)}`;
      const rB = (c.motB?.tags||[]).join('、') || `總評 ${sgn(c.evB.dOvr)}`;
      return `<div class="mc">
        <div class="mc-hd"><span class="rk">${i+1}</span>${logo(c.bAbbr,'')}<b>${c.bAbbr} ${esc(D.teams[c.bAbbr].zh)}</b><span class="fair${fair?'':' mid'}">${fair?'價值相當':'價值差 '+f1(Math.abs(c.diff))}</span></div>
        <div class="mc-pk"><div class="c"><small>${st.teamA} 送出</small>${aSide}</div><span class="a">⇄</span><div class="c"><small>${c.bAbbr} 送出</small>${bSide}</div></div>
        <div class="mc-ft"><span><b>${st.teamA}</b> ${esc(rA)} ｜ <b>${c.bAbbr}</b> ${esc(rB)}</span><button type="button" class="btn sm pri" data-apply-am="${i}">帶入交易機</button></div>
      </div>`;}).join('')}</div>`;
  return `<section class="am" id="am">
    <div class="sec-hd"><h2><span class="kick">自動配對</span>幫 ${st.teamA} 找交易對象</h2>
      <button type="button" class="btn pri" data-act="run-am">開始配對</button></div>
    <div class="am-sub">用 ${st.teamA} 目前要送出的${A.p.length+A.k.length?'：'+A.p.map(p=>esc(p.name)).concat(A.k.map(pkName)).join('、'):'球員（先在名單點選）'}，掃描其他 29 隊。</div>
    <div class="am-ctrl">
      <div class="g"><span>想要</span><div class="seg">${pill('pos','AUTO','自動')}${pill('pos','G','後衛')}${pill('pos','W','側翼')}${pill('pos','B','內線')}${pill('pos','ALL','不限')}</div></div>
      <div class="g"><span>補強</span><div class="seg">${pill('need','AUTO','自動（'+tA.needs.attrs.map(k=>ATTR_ZH[k]).join('＋')+'）')}${Object.entries(ATTR_ZH).map(([k,v])=>pill('need',k,v)).join('')}</div></div>
      <button type="button" class="tog" data-act="am-picks" aria-pressed="${st.amPicks}"><i></i>用選秀權補差價</button>
    </div>
    ${body}
  </section>`;
}

function renderSim(){
  const ft = D.featuredTrade;
  const banner = snap ? `<div class="banner"><span class="kick">交易前</span><span class="bt">現在顯示 ${esc(ft.date)} 交易前的 ${ft.teamA}、${ft.teamB} 陣容<small>可以自由調整這筆交易，看換成別的條件會怎樣</small></span><button type="button" class="btn sm" data-act="unrewind">回到現在的陣容</button></div>`
    : ft ? `<div class="banner"><span class="kick">本週大交易</span><span class="bt">${esc(ft.subtitle||ft.title)}<small>${esc(ft.date)} · ${esc(D.teams[ft.teamA]?.zh||ft.teamA)}和${esc(D.teams[ft.teamB]?.zh||ft.teamB)}</small></span><button type="button" class="btn sm" data-act="load-feat">帶入交易機</button><button type="button" class="btn sm ghost" data-sub-go="review">看拆解</button></div>` : '';
  return banner + `
    <div class="vs">${plate('A')}<div class="vs-mid">VS</div>${plate('B')}</div>
    <div class="slips" style="margin-top:-10px">${slip('A')}<div class="arr">⇄</div>${slip('B')}</div>
    ${verdict()}
    <div class="seg mob-seg"><button type="button" data-mob="A" aria-pressed="${st.mobSide==='A'}">${st.teamA} 名單</button><button type="button" data-mob="B" aria-pressed="${st.mobSide==='B'}">${st.teamB} 名單</button></div>
    <div class="rosters">${roster('A')}${roster('B')}</div>
    ${autoMatch()}`;
}

/* ---------- 30 隊總覽 ---------- */
function renderTeamsTable(){
  const ft = D.featuredTrade, list = Object.values(D.teams).map(t=>snap&&t.abbr===ft.teamA?snap.A:snap&&t.abbr===ft.teamB?snap.B:t);   // 總覽永遠是現在的陣容
  const valOf = (t,k) => k==='abbr'?t.abbr : k==='w'?t.w : k==='ovr'?t.ovr : k==='ortg'?t.ortg : k==='drtg'?-t.drtg : k==='payroll'?t.payroll : k==='frp'?t.picks.firstCount : k==='pkTv'?t.picks.totalPickTv : (t.attrs[k]||0);
  list.sort((a,b)=>{ const va = valOf(a,st.sortK), vb = valOf(b,st.sortK); return typeof va==='string' ? va.localeCompare(vb)*st.sortDir : (va - vb)*st.sortDir; });
  const th = (k,label,cls='') => `<th class="${cls}${st.sortK===k?' sorted':''}" data-sort="${k}">${label}${st.sortK===k?(st.sortDir<0?' ▾':' ▴'):''}</th>`;
  const nCol = 7 + D.attrMeta.length;
  const rows = list.map(t=>{
    const open = st.openTeam === t.abbr;
    const det = open ? `<tr><td colspan="${nCol}" class="det">
      <div class="sec-hd"><b>${t.abbr} ${esc(t.zh)}：最有價值的球員與首輪籤</b><button type="button" class="btn pri sm" data-open-sim="${t.abbr}">用 ${t.abbr} 開交易機</button></div>
      <div class="det-g">
        <div>${t.players.slice(0,8).map(p=>`<div class="li"><span><span class="pos">${p.pos}</span>${esc(p.name)}<small>${Math.floor(p.age)} 歲 · 總評 ${f1(p.ovr)} · ${fmtM(p.sal)} 剩 ${p.yrs} 年</small></span><b class="n${p.tv<0?' dn':''}">${f1(p.tv)}</b></div>`).join('')}</div>
        <div>${t.picks.firsts.map(pk=>`<div class="li"><span>${pkName(pk)}<small>${esc(pkSub(pk))}</small></span><b class="n">${f1(pk.tv)}</b></div>`).join('')||'<div class="hint">沒有首輪籤</div>'}
          ${t.picks.seconds.length?`<div class="hint" style="margin-top:8px">另持有 ${t.picks.seconds.length} 支次輪籤（${t.picks.seconds.slice(0,4).map(pk=>pk.year+' '+pk.orig).join('、')}${t.picks.seconds.length>4?'…':''}）</div>`:''}
        </div>
      </div></td></tr>` : '';
    return `<tr class="trow${open?' open':''}" data-trow="${t.abbr}">
      <td class="l tm"><span class="tmw">${logo(t.abbr,'')}<span>${t.abbr}<small>${esc(t.zh)}</small></span></span></td>
      <td>${t.w}-${t.l}</td>
      <td class="${tier(t.ovr)}">${f1(t.ovr)}</td>
      <td class="${t.ortg>=0?'up':'dn'}">${sgn(t.ortg)}</td>
      <td class="${t.drtg<=0?'up':'dn'}">${sgn(-t.drtg)}</td>
      ${D.attrMeta.map(a=>`<td class="${tier(t.attrs[a.key])}">${f1(t.attrs[a.key])}</td>`).join('')}
      <td class="salc">${fmtM(t.payroll)}<small>${CAP_ZH[t.capTier]||esc(t.capTier)}</small></td>
      <td>${t.picks.firstCount}</td>
      <td class="l needc">${t.needs.attrs.map(k=>ATTR_ZH[k]).join('、')}</td>
    </tr>${det}`;
  }).join('');
  return `<div class="hint">點欄位標題排序，點球隊看最有價值的球員與首輪籤。薪資上限 ${fmtM(D.cba.cap)}　奢侈稅線 ${fmtM(D.cba.tax)}　第一土豪線 ${fmtM(D.cba.apron1)}　第二土豪線 ${fmtM(D.cba.apron2)}</div>
  <div class="tbox"><table>
    <thead><tr>${th('abbr','球隊','l')}${th('w','戰績')}${th('ovr','總評')}${th('ortg','進攻')}${th('drtg','防守')}
      ${D.attrMeta.map(a=>th(a.key,a.zh)).join('')}${th('payroll','總薪資')}${th('frp','首輪籤')}<th class="l">最缺</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

/* ---------- 焦點交易 ---------- */
function renderReview(){
  const ft = D.featuredTrade;
  if(!ft) return '<div class="hint">這週沒有焦點交易。</div>';
  const pmap = {}; for(const t of Object.values(D.teams)) for(const p of t.players) pmap[p.id] = p;
  const aPs = ft.aOutPlayers.map(id=>pmap[id]).filter(Boolean), bPs = ft.bOutPlayers.map(id=>pmap[id]).filter(Boolean), bPks = ft.bOutPicks||[];
  const aTv = aPs.reduce((s,p)=>s+p.tv,0), bPkTv = bPks.reduce((s,x)=>s+x.tv,0), bTv = bPs.reduce((s,p)=>s+p.tv,0) + bPkTv;
  const aSal = aPs.reduce((s,p)=>s+p.sal,0), bSal = bPs.reduce((s,p)=>s+p.sal,0);
  const diff = +(bTv - aTv).toFixed(1);   // >0：A 隊（送出 aPs 的一方）拿到較多
  const A = ft.teamA, B = ft.teamB, zA = D.teams[A]?.zh||A, zB = D.teams[B]?.zh||B;
  const win = Math.abs(diff) <= 4 ? '雙方差不多' : diff > 0 ? `${zA}帳面多賺` : `${zB}帳面多賺`;
  const pRow = p => `<div class="pc" style="--tc:var(--c)"><span class="hs">${head(p.id)}</span><span class="nm"><b>${esc(p.name)}</b><small><span class="pos">${p.pos}</span>${Math.floor(p.age)} 歲 · ${fmtM(p.sal)} 剩 ${p.yrs} 年</small></span><span class="st"><b class="${tier(p.ovr)}">${f1(p.ovr)}</b><small>總評</small></span><span class="st"><b class="${p.tv<0?'dn':''}">${f1(p.tv)}</b><small>價值</small></span><span></span></div>`;
  const kRow = pk => `<div class="pc" style="--tc:var(--c)"><span class="hs pk">${pk.year}</span><span class="nm"><b>${pkName(pk)}</b><small>${esc(pkSub(pk))}</small></span><span class="st"><b class="mu">—</b><small>總評</small></span><span class="st"><b>${f1(pk.tv)}</b><small>價值</small></span><span></span></div>`;
  const side = (abbr, zh, items, tv, sal) => `<div class="ft-side" style="--tc:${tc(abbr)};--c:${tc(abbr)}"><div class="sh"><span class="kick tc">${zh} 拿到</span><span class="slip-sum">價值<b>${f1(tv)}</b>　年薪<b>${fmtM(sal)}</b></span></div>${items}</div>`;
  const m = bPs[0], mu = aPs[0], mann = bPs[1];
  return `<div class="ft">
    <div class="sec-hd"><h2><span class="kick">${esc(ft.date)}</span>${esc(ft.title)}</h2><button type="button" class="btn pri" data-act="load-feat">帶入交易機自己調</button></div>
    <div class="ft-g">
      ${side(B, zB, aPs.map(pRow).join(''), aTv, aSal)}
      <div class="ft-mid"><small>價值差</small><b class="${Math.abs(diff)<=4?'':'up'}">${f1(Math.abs(diff))}</b><span>${win}</span><small>薪資差 ${fmtM(Math.abs(aSal-bSal))}，符合規定</small></div>
      ${side(A, zA, bPs.map(pRow).join('') + bPks.map(kRow).join(''), bTv, bSal)}
    </div>
    ${m&&mu ? `<ul class="pts">
      <li><b>即戰力</b><span>${esc(m.name)}（總評 ${f1(m.ovr)}）和 ${esc(mu.name)}（${f1(mu.ovr)}）差不多。</span></li>
      <li><b>合約</b><span>${esc(m.name)} 年薪 ${fmtM(m.sal)} 只剩 ${m.yrs} 年、大 ${Math.round(m.age-mu.age)} 歲；${esc(mu.name)} 還有 ${mu.yrs} 年合約，所以價值較高（${f1(mu.tv)} 對 ${f1(m.tv)}）。</span></li>
      <li><b>${zB}</b><span>用 ${bPks.filter(x=>x.round===1).length} 支首輪＋${bPks.filter(x=>x.round===2).length} 支次輪（價值 ${f1(bPkTv)}）換到年輕側翼${mann?`，還甩掉 ${esc(mann.name)} 的合約（價值 ${f1(mann.tv)}）`:''}。</span></li>
      <li><b>結論</b><span>${win}${Math.abs(diff)>4?` ${f1(Math.abs(diff))}，大約一支中後段首輪`:''}；前提是${zA}留得住 ${esc(m.name)}。</span></li>
    </ul>` : ''}
    <details class="how"><summary>交易價值怎麼算</summary>
      <p>以球員總評當實力底分（越強加越多，明星有溢價），再加上年齡（20–24 歲加分、30 歲以上扣分）與合約（合理年薪減實際年薪，逐年累計）。選秀權依預估順位換算（第 1 順位約 68、第 10 約 30、第 20 約 17），越遠的年份打折，有保護條款再扣。</p>
    </details>
  </div>`;
}

function render(){
  if(!D) return;
  $$('.subtabs button').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.sub===subTab)));
  const box = $('#trBody');
  box.style.cssText = 'display:flex;flex-direction:column;gap:18px';
  box.innerHTML = subTab==='teams' ? renderTeamsTable() : subTab==='review' ? renderReview() : renderSim();
  dock();
}

root.addEventListener('click',e=>{
  const t = e.target;
  if(st.picker && !t.closest('.tpop') && !t.closest('[data-picker]')){ st.picker = null; render(); return; }
  const sub = t.closest('.subtabs button[data-sub],[data-sub-go]');
  if(sub){ subTab = sub.dataset.sub || sub.dataset.subGo; render(); toTop(); return; }
  const act = t.closest('[data-act]');
  if(act){
    const a = act.dataset.act;
    if(a==='load-feat') loadFeatured();
    else if(a==='load-cason') loadCasonExample();
    else if(a==='run-am') runAutoMatch();
    else if(a==='unrewind'){ unrewind(); render(); }
    else if(a==='am-picks'){ st.amPicks = !st.amPicks; render(); }
    else if(a==='to-verdict') root.getElementById('verdict')?.scrollIntoView({behavior:'smooth',block:'center'});
    else if(a==='clear-all'){ st.aPlayers.clear(); st.aPicks.clear(); st.bPlayers.clear(); st.bPicks.clear(); st.amResults=null; render(); }
    return;
  }
  const pk = t.closest('[data-picker]');
  if(pk){ st.picker = st.picker===pk.dataset.picker ? null : pk.dataset.picker; render(); return; }
  const stm = t.closest('[data-set-team]');
  if(stm){ const [s,v]=stm.dataset.setTeam.split(':'); unrewind();
    if(s==='A'){ st.teamA=v; st.aPlayers.clear(); st.aPicks.clear(); st.amResults=null; st.tabA='players'; }
    else { st.teamB=v; st.bPlayers.clear(); st.bPicks.clear(); st.tabB='players'; }
    st.picker=null; render(); return; }
  const mob = t.closest('[data-mob]');
  if(mob){ st.mobSide = mob.dataset.mob; render(); return; }
  const am = t.closest('[data-am]');
  if(am){ const [k,v]=am.dataset.am.split(':'); if(k==='pos')st.amPos=v; else st.amNeed=v; render(); return; }
  const atab = t.closest('[data-atab]');
  if(atab){ const [s,v]=atab.dataset.atab.split(':'); if(s==='A')st.tabA=v; else st.tabB=v; render(); return; }
  const tp = t.closest('[data-tog-p]');
  if(tp){ const [s,id]=tp.dataset.togP.split(':'); const set=s==='A'?st.aPlayers:st.bPlayers; set.has(id)?set.delete(id):set.add(id); render(); return; }
  const tpk = t.closest('[data-tog-pk]');
  if(tpk){ const [s,id]=tpk.dataset.togPk.split(':'); const set=s==='A'?st.aPicks:st.bPicks; set.has(id)?set.delete(id):set.add(id); render(); return; }
  const rmp = t.closest('[data-rm-p]');
  if(rmp){ const [s,id]=rmp.dataset.rmP.split(':'); (s==='A'?st.aPlayers:st.bPlayers).delete(id); render(); return; }
  const rmpk = t.closest('[data-rm-pk]');
  if(rmpk){ const [s,id]=rmpk.dataset.rmPk.split(':'); (s==='A'?st.aPicks:st.bPicks).delete(id); render(); return; }
  const ap = t.closest('[data-apply-am]');
  if(ap && st.amResults){
    const c = st.amResults.items[+ap.dataset.applyAm];
    if(c){
      st.teamB = c.bAbbr;
      st.bPlayers = new Set(c.bOutP.map(p=>p.id));
      st.bPicks = new Set(c.bOutPk.map(x=>x.id));
      for(const p of (c.extraAP||[])) st.aPlayers.add(p.id);
      for(const pk of (c.extraAPk||[])) st.aPicks.add(pk.id);
      render(); toTop();
    }
    return;
  }
  const so = t.closest('th[data-sort]');
  if(so){ const k=so.dataset.sort; if(st.sortK===k)st.sortDir*=-1; else{st.sortK=k;st.sortDir=k==='abbr'?1:-1;} render(); return; }
  const osim = t.closest('[data-open-sim]');
  if(osim){ unrewind(); st.teamA=osim.dataset.openSim; if(st.teamB===st.teamA) st.teamB=st.teamA==='NOP'?'OKC':'NOP'; st.aPlayers.clear(); st.aPicks.clear(); st.amResults=null; subTab='sim'; render(); toTop(); return; }
  const tr = t.closest('tr[data-trow]');
  if(tr){ st.openTeam = st.openTeam===tr.dataset.trow ? null : tr.dataset.trow; render(); return; }
});
root.addEventListener('keydown',e=>{ if(e.key==='Escape' && st.picker){ st.picker=null; render(); } });

function ensure(){
  if(D) return Promise.resolve(D);
  if(loading) return loading;
  loading = fetch('/trade-data.json').then(r=>{
    if(!r.ok) throw new Error('HTTP '+r.status);
    return r.json();
  }).then(d=>{ D=d; render(); return d; }).catch(err=>{
    $('#trBody').innerHTML = '<div class="hint">交易資料暫時載入不了，請稍後重新整理。</div>';
    loading = null;
  });
  return loading;
}

window.PureTrade = {
  ensure,
  open(arg){ if(arg && D?.teams?.[arg]){ st.teamA=arg; if(st.teamB===arg) st.teamB=arg==='NOP'?'OKC':'NOP'; subTab='sim'; render(); } },
  hash(){ return '/trade/'; },
};
})()</script>"""


def embed():
    """名單頁用：回傳 (宿主＋template 的 HTML, 腳本)。宿主放在 .wrap 前面，腳本放在眉頭腳本之前。"""
    tpl = '<template id="tradeTpl"><style>' + STYLE + '</style>' + BODY + '</template>'
    return '<div id="tradeHost"></div>' + tpl, JS
