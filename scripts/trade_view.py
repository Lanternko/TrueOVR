"""交易分頁（嵌進名單頁當第四個檢視，網址 /trade/）。
架構照 rank_view.py / games_view.py：Shadow DOM 隔離樣式、資料放獨立 JSON（trade-data.json，由 build_trade_data.py 產生）。
版面（使用者 2026-12-14：「太醜，要遊戲化（2K、GTA）、清晰文字、直觀操作」）：
  交易機：兩隊隊牌（隊徽、點隊牌換隊；有勾選時直接顯示「會不會同意」＋同起點意願條）→ 雙方「送出」托盤（球員小卡）
          → 判定面板兩段（能不能成交與薪資流向 → 雙方影響）→ 兩隊名單（點一下加入／移除）→ 幫我找交易對象（自動配對）。
          有勾選時底部固定一條判定列。
  減色（使用者 2026-12-15）：不用隊色；顏色只給隊牌「會同意」淡綠、成交徽章綠／紅、補強／變弱標籤綠／紅，其餘靠字級、字重、白灰深淺。
  首屏：電腦版 1440×900 一頁看完頁首＋橫幅＋隊牌（含意願）＋送出托盤＋判定與影響。
  30 隊總覽：屬性、薪資、首輪數，點列展開。
  焦點交易：當週大交易的拆解，可一鍵帶入交易機。
用語：「TV」一律寫「交易價值／價值」；薪資門檻用台灣慣用的「薪資上限／奢侈稅線／第一、第二土豪線」；不用 emoji。

對外 API：window.PureTrade = {ensure(), open(arg), hash()}，檢視切換由 site_header.JS 負責。"""

STYLE = """@import url("https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&display=swap");
*{box-sizing:border-box}
:host{--nf:"Barlow Condensed","Arial Narrow",Impact,sans-serif;--ok:var(--s-up,#3DDC84);--bad:var(--s-down,#FF5A5F);--warn:#F2C94C;
  --c1:#111620;--c2:#171D26;--ln:#252D39;--ln2:#1C232D;--ink:#EEF1F5;--ink2:#A2ACBA;--ink3:#6B7585;
  --okp:#8FDDB0;--okbg:rgba(61,220,132,.05);--okln:rgba(61,220,132,.32);display:block}
.trroot{color:var(--ink);font-family:var(--f-body);font-size:15px}
.trroot,.trroot *{font-style:normal}
.trw{max-width:1360px;margin:0 auto;padding-block:8px 120px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:12px}
@media (min-width:641px){.trw{max-width:min(1360px,calc(var(--tw,1328px) + 32px))}}
button{font:inherit;color:inherit}
button:focus-visible{outline:2px solid #fff;outline-offset:2px}
.num{font-family:var(--nf);font-variant-numeric:tabular-nums}
.t6{color:var(--t6,#C9A2FF)}.t4{color:var(--t4,#F2C94C)}.t3{color:var(--t3,#5CB8FF)}.t2{color:var(--t2,#E9EDF2)}.t1{color:var(--t1,#7F8896)}
.up{color:var(--ok)}.dn{color:var(--bad)}.mu{color:var(--ink3)}
/* 減色：總評只靠明度與字重分層（≥85 純白粗體，其餘灰白） */
.ovh{color:#fff;font-weight:800}.ovl{color:#C3CAD4;font-weight:600}

/* 頁首：大標題＋主機選單式分頁 */
.hd{display:flex;justify-content:space-between;align-items:center;gap:16px;border-bottom:1px solid var(--ln);padding-bottom:8px;flex-wrap:wrap}
h1{margin:0;font:900 2.1rem/1 var(--f-body);letter-spacing:.02em}
.subtabs{display:flex;gap:4px;padding:4px;border-radius:999px;background:rgba(255,255,255,.05)}
.subtabs button{background:none;border:0;border-radius:999px;color:#7D8796;font-weight:700;font-size:.95rem;padding:7px 18px;cursor:pointer;white-space:nowrap;transition:color .15s,background-color .15s}
.subtabs button:hover{color:#fff;background:rgba(255,255,255,.07)}
.subtabs button[aria-selected="true"]{color:#fff;background:rgba(255,255,255,.1);box-shadow:inset 0 0 0 2px #fff}

/* 斜切標題牌 */
.kick{display:inline-block;font:800 15px/1 var(--nf);letter-spacing:.08em;text-transform:uppercase;color:#0A0D12;background:#fff;padding:6px 16px 5px;white-space:nowrap;clip-path:polygon(6px 0,100% 0,calc(100% - 6px) 100%,0 100%)}
.ttl{font:800 1.15rem/1 var(--nf);letter-spacing:.06em;color:#fff;white-space:nowrap}
.sec-hd{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.sec-hd h2{margin:0;font:800 1.35rem/1.2 var(--f-body);display:flex;align-items:center;gap:12px}

/* 按鈕 */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:40px;padding:0 18px;border-radius:999px;border:1px solid var(--ln);background:var(--c2);font-weight:700;font-size:.95rem;cursor:pointer;white-space:nowrap;transition:background-color .15s,border-color .15s,transform .15s}
.btn:hover{border-color:#fff;background:#1E2530;box-shadow:0 0 0 1px rgba(255,255,255,.25)}
.btn:active,.pl-sw:active,.pc .x:active,.seg button:active,.subtabs button:active,.tgrid button:active{transform:scale(.98)}
.pr:active{transform:scale(.995)}
.btn{box-shadow:inset 0 1px 0 rgba(255,255,255,.08)}
.btn.pri{background:#fff;color:#0A0D12;border-color:#fff}
.btn.pri:hover{background:#E4E8EE}
.btn.sm{min-height:34px;padding:0 14px;font-size:.88rem}
.btn.ghost{background:none}

/* 焦點交易橫幅 */
.banner{display:flex;align-items:center;gap:12px;padding:8px 14px;background:var(--c1);border:1px solid var(--ln);border-radius:10px}
.banner .kick{font-size:13px;padding:4px 12px 3px}
.banner .bt{flex:1;min-width:0;font-weight:700;font-size:.95rem;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.banner .bt small{color:var(--ink3);font-weight:500;font-size:.85rem;margin-left:10px}
.banner .btn{flex:none}
.banner .x{flex:none;width:32px;height:32px;margin-right:-6px;border:0;border-radius:8px;background:none;color:var(--ink3);font-size:22px;line-height:1;cursor:pointer}
.banner .x:hover{color:var(--ink);background:var(--c2)}

/* 隊牌：兩隊對戰；兩邊同一個排版方向（不鏡像），意願整合在隊牌裡 */
.vs{display:grid;grid-template-columns:minmax(0,1fr) 52px minmax(0,1fr);align-items:stretch;gap:0}
/* 競技徽章：VS 與 ⇄ 做成斜切膠囊，可以成交時微亮 */
.vs-mid,.slips .arr{display:flex;align-items:center;justify-content:center}
.vbadge{display:inline-flex;align-items:center;justify-content:center;min-width:40px;height:28px;padding:0 8px;font:800 1.05rem/1 var(--nf);letter-spacing:.06em;color:var(--ink2);
  background:linear-gradient(180deg,#1E2531,#10141B);border:1px solid #333D4B;box-shadow:inset 0 1px 0 rgba(255,255,255,.12),0 4px 10px rgba(0,0,0,.45);transform:skewX(-12deg);transition:color .2s,border-color .2s,box-shadow .2s}
.vbadge>span{display:inline-block;transform:skewX(12deg);font-style:italic}
.trroot .vbadge>span{font-style:italic}
.vbadge.sm{min-width:34px;height:24px;font-size:1rem}
.vbadge.hot{color:var(--okp);border-color:var(--okln);box-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 0 14px rgba(61,220,132,.28)}
/* 主機儀表板材質：極淡斜紋＋頂部 1px 高光邊＋深層陰影 */
.plate,.slip,.verdict,.ros,.am,.banner{box-shadow:inset 0 1px 0 rgba(255,255,255,.07),0 10px 28px rgba(0,0,0,.38)}
.plate{position:relative;display:grid;grid-template-columns:56px minmax(0,1fr) auto;align-items:center;gap:14px;padding:12px 16px;
  background:repeating-linear-gradient(-45deg,rgba(255,255,255,.014) 0 2px,transparent 2px 7px),linear-gradient(180deg,#151B25,var(--c1) 70%);
  border:1px solid var(--ln);border-bottom-color:var(--ln2);border-radius:12px 12px 0 0;box-shadow:inset 0 1px 0 rgba(255,255,255,.10),0 10px 28px rgba(0,0,0,.38);transition:background-color .2s,border-color .2s,box-shadow .2s}
.plate.yes{background:repeating-linear-gradient(-45deg,rgba(255,255,255,.014) 0 2px,transparent 2px 7px),linear-gradient(180deg,rgba(61,220,132,.07),var(--okbg) 70%),var(--c1);border-color:var(--okln);box-shadow:inset 0 1px 0 rgba(143,221,176,.22),0 0 0 1px rgba(61,220,132,.06),0 10px 28px rgba(0,0,0,.38)}
.plate>*{position:relative;z-index:1}
.plate>.pl-bg{position:absolute;inset:0;z-index:0;overflow:hidden;border-radius:inherit;pointer-events:none}
.pl-bg .wm{position:absolute;right:-26px;top:50%;width:170px;height:170px;transform:translateY(-50%) rotate(-8deg);opacity:.06;display:flex;align-items:center;justify-content:center}
.pl-bg .wm img{width:100%;height:100%;object-fit:contain;filter:grayscale(1) brightness(1.6)}
.pl-bg .wm b{display:none;font:800 96px/1 var(--nf);letter-spacing:-.02em;color:#fff}
.pl-bg .wm.off b{display:block;opacity:.75}
/* 隊徽（載不到時換成暗金屬斜切徽章＋縮寫） */
.crest{position:relative;display:inline-flex;align-items:center;justify-content:center;flex:none;width:30px;height:30px;font-size:10px}
.crest img{width:100%;height:100%;object-fit:contain;display:block}
.crest b{display:none}
.crest.off b{display:flex;align-items:center;justify-content:center;width:100%;height:100%;font:800 1em/1 var(--nf);letter-spacing:.04em;color:#E8ECF2;
  background:linear-gradient(160deg,#4A5566 0%,#262E3A 46%,#151A22 100%);clip-path:polygon(50% 0,100% 14%,100% 62%,50% 100%,0 62%,0 14%);text-shadow:0 1px 0 rgba(0,0,0,.6);padding-bottom:.25em}
.plate .crest.lg{width:56px;height:56px;font-size:17px;filter:drop-shadow(0 3px 6px rgba(0,0,0,.55))}
.pl-ab{font:800 1.85rem/.95 var(--nf);letter-spacing:.03em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pl-ab small{font:600 .95rem var(--f-body);color:var(--ink2);letter-spacing:0;margin-left:8px}
.pl-meta{margin-top:4px;display:flex;flex-wrap:wrap;gap:2px 14px;font-size:.84rem;color:var(--ink3)}
.pl-meta b{font:700 1.08rem var(--nf);color:var(--ink);margin-left:4px;font-variant-numeric:tabular-nums}
.pl-need{margin-top:4px;font-size:.84rem;color:var(--ink3)}
.pl-need b{color:var(--ink2);font-weight:700}
/* 意願：文字＋同起點（由左往右）細條 */
.pl-will{margin-top:8px;display:grid;grid-template-columns:28px minmax(0,1fr);align-items:center;gap:0 10px}
.pl-will .wm2{display:flex;flex-direction:column;gap:5px;min-width:0}
.pl-will .wl{display:flex;align-items:baseline;gap:10px;min-width:0}
/* 總管表情（自製 SVG）：會同意＝笑臉、考慮中＝平淡臉、不會同意＝生氣臉 */
.face{width:28px;height:28px;display:block;border-radius:50%;color:var(--ink2)}
.face circle.rim{fill:#141A23;stroke:currentColor;stroke-width:1.6}
.face .ft{fill:none;stroke:currentColor;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
.face .fe{fill:currentColor}
.face.yes{color:var(--okp);box-shadow:0 0 10px rgba(61,220,132,.30)}
.face.maybe{color:#B5BDC9}
.face.no{color:#B97C80}
.pl-will .wl b{font-weight:800;font-size:1rem;white-space:nowrap}
.pl-will .wl span{font-size:.84rem;color:var(--ink3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.pl-will.yes .wl b{color:var(--okp)}.pl-will.maybe .wl b{color:var(--ink2)}.pl-will.no .wl b{color:var(--ink3)}
.pl-will.yes .wl span{color:var(--ink2)}
.pl-will .wl b{letter-spacing:.03em}
.wbar{height:4px;border-radius:2px;background:#232A35;overflow:hidden}
.wbar i{display:block;height:100%;border-radius:2px;background:var(--ink3);transition:width .35s cubic-bezier(.2,.8,.2,1),box-shadow .3s}
.pl-will.yes .wbar i{background:linear-gradient(90deg,rgba(143,221,176,.55),var(--okp));box-shadow:0 0 8px rgba(61,220,132,.35)}.pl-will.maybe .wbar i{background:var(--ink2)}
.pl-sw{align-self:start;border:1px solid var(--ln);background:none;border-radius:999px;padding:6px 12px;font-weight:700;font-size:.84rem;color:var(--ink2);cursor:pointer;white-space:nowrap}
.pl-sw:hover,.pl-sw[aria-expanded="true"]{background:#fff;color:#0A0D12;border-color:#fff}
.tpop{position:absolute;z-index:20;top:calc(100% + 8px);left:0;right:0;padding:12px;background:#0E1218;border:1px solid rgba(255,255,255,.18);border-radius:12px;box-shadow:0 18px 40px rgba(0,0,0,.55)}
.tpop-t{font-size:.84rem;color:var(--ink2);margin:0 2px 8px;text-align:left}
.tgrid{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px}
.tgrid button{display:flex;flex-direction:column;align-items:center;gap:3px;padding:8px 2px 6px;border:1px solid var(--ln);border-radius:8px;background:var(--c2);cursor:pointer;font:700 .9rem var(--nf);letter-spacing:.04em}
.tgrid button .crest{width:30px;height:30px;font-size:10px}
.tgrid button:hover{border-color:#fff}
.tgrid button[aria-pressed="true"]{box-shadow:inset 0 0 0 2px #fff;border-color:#fff}
.tgrid button:disabled{opacity:.25;cursor:not-allowed}

/* 送出托盤 */
.slips{display:grid;grid-template-columns:minmax(0,1fr) 52px minmax(0,1fr);align-items:stretch;margin-top:-12px}
.slip{display:flex;flex-direction:column;gap:6px;padding:10px 12px 12px;background:var(--c1);border:1px solid var(--ln);border-top:0;border-radius:0 0 12px 12px;min-height:88px}
.slip-hd{display:flex;justify-content:flex-start;align-items:baseline;gap:14px}
.slip-sum{font-size:.84rem;color:var(--ink3);white-space:nowrap}
.slip-sum b{font:700 1.08rem var(--nf);color:var(--ink);margin-left:3px}
.slot-empty{flex:1;display:flex;align-items:center;justify-content:center;text-align:center;border:1px dashed #2A3340;border-radius:8px;color:var(--ink3);font-size:.9rem;padding:10px;line-height:1.4}
.pc{position:relative;display:grid;grid-template-columns:52px minmax(0,1fr) 56px 56px 30px;align-items:center;gap:10px;padding:4px 8px 4px 4px;background:var(--c2);border:1px solid var(--ln2);border-radius:8px;animation:pin .22s cubic-bezier(.2,.7,.2,1)}
@keyframes pin{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.pc .hs{width:52px;height:40px;border-radius:6px;overflow:hidden;background:#0E1218;display:flex;align-items:flex-end;justify-content:center}
.pc .hs img{width:54px;display:block}
/* 頭像載不到：球員姓名縮寫徽章 */
.ini{display:none}
.hs.noimg{align-items:center!important;background:linear-gradient(160deg,#28303C,#141920)!important}
.hs.noimg .ini{display:block;font:800 1rem/1 var(--nf);letter-spacing:.06em;color:var(--ink2);font-style:normal}
.pc .hs.pk{align-items:center;font:800 .95rem var(--nf);color:var(--ink2);letter-spacing:.04em}
.pc .nm{min-width:0}
.pc .nm b{display:block;font-weight:700;font-size:.96rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pc .nm small{display:block;color:var(--ink2);font-size:.82rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pc .st{text-align:right;line-height:1}
.pc .st b{display:block;font:700 1.3rem var(--nf);font-variant-numeric:tabular-nums}
.pc .st b.ovl{font-weight:700}
.pc .st small{font-size:.7rem;color:var(--ink3)}
.pc .x{width:28px;height:28px;border-radius:50%;border:1px solid var(--ln);background:none;color:var(--ink2);cursor:pointer;font-size:1.05rem;line-height:1}
.pc .x:hover{background:#fff;border-color:#fff;color:#0A0D12}
/* 選秀權：單行緊湊列，省首屏高度 */
.pc.pk{padding-block:3px}
.pc.pk .hs{height:26px;font-size:.84rem}
.pc.pk .nm{display:flex;align-items:baseline;gap:10px}
.pc.pk .nm b{flex:none;font-size:.9rem}
.pc.pk .nm small{flex:1;min-width:0}
.pc.pk .st small{display:none}
.pc.pk .st b{font-size:1.1rem}
.pc.pk .x{width:24px;height:24px;font-size:.95rem}

/* 判定面板：兩段（成交判定與金額 → 雙方影響）。意願已併入隊牌。顏色只給成交徽章與補強／變弱標籤 */
.verdict{display:flex;flex-direction:column;background:var(--c1);border:1px solid var(--ln);border-radius:12px;overflow:hidden}
.verdict.idle{padding:14px 18px}
.v-l{padding:12px 16px}
.v-l+.v-l{border-top:1px solid var(--ln2)}
.v-2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px 28px}
/* 上段：成交判定 */
.v-deal{display:flex;align-items:center;gap:10px 18px;flex-wrap:wrap}
.badge{display:inline-flex;align-items:center;min-height:30px;padding:0 14px;border-radius:999px;font-weight:800;font-size:.95rem;white-space:nowrap;border:1px solid currentColor}
.badge.ok{color:var(--ok);background:linear-gradient(180deg,rgba(61,220,132,.16),rgba(61,220,132,.06));box-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 0 14px rgba(61,220,132,.22)}
.badge.bad{color:var(--bad);background:linear-gradient(180deg,rgba(255,90,95,.13),rgba(255,90,95,.05));box-shadow:inset 0 1px 0 rgba(255,255,255,.10)}
.badge{letter-spacing:.04em}
.flow{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:.88rem;color:var(--ink3);flex:1;min-width:0}
.flow b{color:var(--ink);font-weight:700;font-variant-numeric:tabular-nums}
.flow .sep{color:var(--ln)}
.v-ok{font-size:.84rem;color:var(--ink3);white-space:nowrap}
.v-iss{margin:10px 0 0;padding:0;list-style:none;display:flex;flex-direction:column;gap:6px}
.v-iss li{padding:8px 12px;border-radius:8px;border:1px solid var(--ln);background:var(--c2);font-size:.88rem;line-height:1.5;color:var(--ink)}
.v-iss li.warn{color:var(--ink2)}
.v-iss li b{font-weight:800}
.v-iss li small{display:block;color:var(--ink2);font-size:.84rem;margin-top:1px}
/* 下段：影響（純字級、白灰，不染色） */
.imp{min-width:0}
.imp-hd{font:800 .9rem var(--nf);letter-spacing:.08em;color:var(--ink3);margin-bottom:4px}
.kl{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 20px}
.kl>span{display:inline-flex;align-items:baseline;gap:6px;white-space:nowrap}
.kl small{font-size:.8rem;color:var(--ink3);font-weight:700}
.kl b{font:700 1.3rem/1.2 var(--nf);color:#fff;font-variant-numeric:tabular-nums}
.kl b .fr{color:var(--ink3);font-weight:600}
.kl em{font:600 .95rem var(--nf);color:var(--ink2);font-variant-numeric:tabular-nums}
.kl em.sm{font:500 .82rem var(--f-body);color:var(--ink3)}
.att{display:flex;flex-wrap:wrap;align-items:center;gap:5px 6px;margin-top:6px}
.att .h{font-size:.8rem;font-weight:800;margin-right:2px}
.att .h.up{color:var(--ok)}.att .h.dn{color:var(--bad);margin-left:8px}
.att span.t{display:inline-flex;align-items:baseline;gap:4px;padding:1px 8px;border-radius:5px;font-size:.82rem;font-weight:700}
.att span.t.up{color:var(--okp);background:rgba(61,220,132,.08);box-shadow:inset 0 1px 0 rgba(143,221,176,.16)}
.att span.t.dn{color:#F0989B;background:rgba(255,90,95,.08);box-shadow:inset 0 1px 0 rgba(240,152,155,.14)}
.att span.t b{font:700 .95rem var(--nf);font-variant-numeric:tabular-nums}
.att-n{font-size:.82rem;color:var(--ink3)}
.idle-t{font-size:.98rem;line-height:1.55;color:var(--ink2)}
.idle-t b{color:var(--ink)}
.idle-act{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px}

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
.pr.sel{background:rgba(255,255,255,.07)}
.pr .ck{width:22px;height:22px;border-radius:6px;border:2px solid #3A4452;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:.9rem;line-height:1;color:#3A4452}
.pr:hover .ck{border-color:#fff;color:#fff}
.pr.sel .ck{background:#fff;border-color:#fff;color:#0A0D12}
.pr .hs{width:50px;height:38px;overflow:hidden;display:flex;align-items:flex-end;justify-content:center;border-radius:6px;background:#161C25}
.pr .hs img{width:52px;display:block}
.pr .hs.pk{align-items:center;font:800 .9rem var(--nf);color:var(--ink2);letter-spacing:.04em}
.pr .nm{min-width:0}
/* 首輪／次輪區分（2026-12-17）：首輪 R1 牌淡藍、次輪名稱細字灰白 */
.pr.r1 .hs.pk,.pc.r1 .hs.pk{color:#9FD4FF;background:rgba(92,184,255,.12);box-shadow:inset 0 0 0 1px rgba(92,184,255,.38)}
.pr.r2 .hs.pk,.pc.r2 .hs.pk{color:var(--ink3)}
.pr.r2 .nm b,.pc.pk.r2 .nm b{font-weight:400;color:var(--ink2)}
.pr .nm b{display:block;font-weight:700;font-size:1rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pr .nm small{display:block;color:var(--ink3);font-size:.8rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:1px}
.pr .ov{font:700 1.4rem var(--nf);text-align:right;font-variant-numeric:tabular-nums}
.pr .ov.ovl{font-weight:600}
.pr .sal{text-align:right;font-size:.9rem;font-variant-numeric:tabular-nums;line-height:1.15}
.pr .sal small{display:block;color:var(--ink3);font-size:.75rem}
.pr .val{text-align:right;font:700 1.25rem var(--nf);font-variant-numeric:tabular-nums;color:var(--ink2)}
.pr .val.mu{color:var(--ink3)}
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
.tog[aria-pressed="true"] i{background:#fff}
.tog[aria-pressed="true"] i::after{background:#0A0D12}
.tog[aria-pressed="true"] i::after{transform:translateX(16px)}
.am-msg{color:var(--ink2);font-size:.95rem}
.am-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:12px}
.mc{display:flex;flex-direction:column;gap:10px;padding:14px;background:var(--c2);border:1px solid var(--ln);border-radius:10px;transition:border-color .15s,transform .15s}
.mc:hover{border-color:#fff}
.mc-hd{display:flex;align-items:center;gap:10px}
.mc-hd .crest{width:34px;height:34px;font-size:11px}
.mc-hd b{font-size:1.05rem;flex:1}
.mc-hd .rk{font:800 1.1rem var(--nf);color:var(--ink3)}
.fair{padding:3px 10px;border-radius:99px;font-size:.8rem;font-weight:700;white-space:nowrap;background:rgba(255,255,255,.08);color:var(--ink)}
.fair.mid{color:var(--ink3)}
.mc-pk{display:grid;grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr);gap:6px;align-items:start;padding:10px 12px;background:#0E1218;border-radius:8px;font-size:.88rem}
.mc-pk .c small{display:block;color:var(--ink3);font-size:.76rem;margin-bottom:3px}
.mc-pk .c div{line-height:1.45}
.mc-pk .c em{color:var(--ink3);font-size:.8rem}
.mc-pk .a{color:var(--ink3);text-align:center;font-weight:800;padding-top:16px}
.mc-ft{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:.85rem;color:var(--ink2)}

/* 底部判定列 */
.dock{position:fixed;left:0;right:0;bottom:0;z-index:40;padding:8px max(16px,env(safe-area-inset-right,0px)) calc(8px + env(safe-area-inset-bottom,0px)) max(16px,env(safe-area-inset-left,0px));
  background:rgba(8,10,14,.94);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border-top:1px solid rgba(255,255,255,.12);transform:translateY(110%);transition:transform .25s cubic-bezier(.2,.7,.2,1)}
.dock.on{transform:none}
.dock-in{max-width:1328px;margin:0 auto;display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:20px;align-items:center}
.dock .dm span{white-space:nowrap}
.dock .ds{display:flex;align-items:center;gap:10px;font-weight:800;font-size:1rem;white-space:nowrap}
.dock .ds i{width:12px;height:12px;border-radius:50%;background:var(--st)}
.dock.ok{--st:var(--ok)}.dock.bad{--st:var(--bad)}
.dock .dm{display:flex;flex-wrap:wrap;gap:4px 16px;align-items:center;font-size:.9rem;color:var(--ink2);min-width:0}
.dock .dm span b{font-weight:800;margin-left:6px}
.dock .dm .yes b{color:var(--okp)}.dock .dm .maybe b{color:var(--ink)}.dock .dm .no b{color:var(--ink3)}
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
td.tm .crest{width:30px;height:30px;font-size:10px}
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
.ft-side{display:flex;flex-direction:column;gap:8px;padding:14px;background:var(--c1);border:1px solid var(--ln);border-radius:12px}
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
  .rosters{grid-template-columns:1fr}
  .rosters .ros:not(.act){display:none}
  .mob-seg{display:flex;align-self:center}
  .ft-g{grid-template-columns:1fr}
  .am-list{grid-template-columns:1fr}
}
@media (max-width:640px){
  h1{font-size:1.8rem}
  .hd{gap:10px}
  .subtabs{width:100%}
  .subtabs button{flex:1;padding:8px 6px;font-size:.92rem}
  .vs,.slips{grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr)}
  .plate{grid-template-columns:36px minmax(0,1fr);grid-template-rows:auto auto;gap:6px 8px;padding:10px;align-items:start}
  .plate .crest.lg{width:38px;height:38px;font-size:12px}
  .pl-bg .wm{width:120px;height:120px;right:-20px}
  .pl-bg .wm b{font-size:64px}
  .pl-will{grid-template-columns:24px minmax(0,1fr);gap:0 8px;align-items:start}
  .face{width:24px;height:24px}
  .vbadge{min-width:0;height:22px;padding:0 4px;font-size:.78rem;letter-spacing:0}
  .vbadge.sm{min-width:0;height:20px;font-size:.8rem}
  .plate .pl-tx{grid-column:1 / -1;grid-row:2}
  .plate .pl-sw{grid-column:2;grid-row:1;justify-self:end;align-self:center}
  .pl-ab{font-size:1.5rem}
  .pl-ab small{display:block;margin:3px 0 0!important;font-size:.8rem;white-space:normal}
  .pl-meta{font-size:.76rem;gap:0 10px}
  .pl-meta b{font-size:.98rem}
  .pl-need{display:none}
  .pl-will{margin-top:6px}
  .pl-will .wl{flex-direction:column;gap:1px}
  .pl-will .wl b{font-size:.92rem}
  .pl-will .wl span{white-space:normal;font-size:.76rem;line-height:1.35}
  .pl-sw{padding:4px 10px;font-size:.76rem}
  .tpop{position:fixed;top:auto;bottom:0;left:0;right:0;border-radius:16px 16px 0 0;padding:14px 14px calc(14px + env(safe-area-inset-bottom,0px))}
  .tgrid{grid-template-columns:repeat(5,minmax(0,1fr))}
  .slip{padding:8px;min-height:80px}
  .slip-hd{flex-direction:column;align-items:flex-start;gap:4px}
  .slip-sum{white-space:normal;line-height:1.35}
  .slip-sum b{white-space:nowrap}
  .pc{grid-template-columns:minmax(0,1fr) 26px;gap:6px;padding:8px}
  .pc .hs{display:none}
  .pc .st{display:none}
  .pc .nm small{white-space:normal}
  .pc.pk .nm{display:block}
  .pc .x{width:26px;height:26px}
  .slot-empty{font-size:.85rem;padding:10px}
  .v-l{padding:12px}
  .v-2.imps{grid-template-columns:1fr;gap:12px}
  .flow{flex-direction:column;gap:2px;font-size:.84rem}
  .v-deal{flex-direction:column;align-items:flex-start;gap:6px}
  .v-ok{white-space:normal}
  .kl{gap:2px 14px}
  .kl b{font-size:1.15rem}
  .flow .sep{display:none}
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
  .dock .ds{font-size:.95rem}
  .dock .dm{flex-direction:column;align-items:flex-start;gap:2px;font-size:.84rem}
  .dock .dc .more{display:none}
  .pts li{grid-template-columns:1fr;gap:2px}
  .banner{flex-wrap:wrap;gap:8px}
  .banner .bt{flex-basis:100%;white-space:normal;order:-1}
  .banner .bt small{display:block;margin:2px 0 0}
  .banner .kick{display:none}
  .banner{position:relative}
  .banner .bt{padding-right:30px}
  .banner .x{position:absolute;top:6px;right:6px;margin:0}
}
/* 遊戲回饋（只在狀態轉變那一刻掛上 fx-*） */
.plate .pl-bg::after{content:"";position:absolute;top:0;bottom:0;left:-60%;width:45%;opacity:0;pointer-events:none;
  background:linear-gradient(105deg,transparent 0%,rgba(143,221,176,.0) 20%,rgba(143,221,176,.28) 50%,rgba(255,255,255,.0) 80%,transparent 100%);transform:skewX(-18deg)}
.plate.fx-yes .pl-bg::after{animation:sweep .55s cubic-bezier(.3,.6,.3,1) both}
.plate.fx-yes{animation:rimpulse .7s ease-out}
.plate.fx-yes .face{animation:pop .36s cubic-bezier(.3,1.6,.5,1) both}
.plate.fx-yes .wbar i{animation:barglow .7s ease-out}
.plate.fx-no .face{animation:shake .28s linear both}
.verdict.fx-deal{animation:dealhit .5s cubic-bezier(.2,.8,.2,1)}
.verdict.fx-deal .badge.ok{animation:badgehit .5s cubic-bezier(.3,1.5,.5,1)}
.vbadge.fx-deal{animation:vbhit .5s cubic-bezier(.3,1.5,.5,1)}
@keyframes sweep{0%{left:-60%;opacity:0}15%{opacity:1}100%{left:115%;opacity:0}}
@keyframes rimpulse{0%{box-shadow:inset 0 1px 0 rgba(143,221,176,.22),0 0 0 1px rgba(61,220,132,.7),0 0 22px rgba(61,220,132,.45)}100%{box-shadow:inset 0 1px 0 rgba(143,221,176,.22),0 0 0 1px rgba(61,220,132,.06),0 10px 28px rgba(0,0,0,.38)}}
@keyframes pop{0%{transform:scale(.85)}55%{transform:scale(1.22)}100%{transform:scale(1)}}
@keyframes barglow{0%{box-shadow:0 0 14px rgba(61,220,132,.9)}100%{box-shadow:0 0 8px rgba(61,220,132,.35)}}
@keyframes shake{0%,100%{transform:translateX(0)}20%{transform:translateX(-3px)}40%{transform:translateX(3px)}60%{transform:translateX(-3px)}80%{transform:translateX(3px)}}
@keyframes dealhit{0%{transform:translateY(0);box-shadow:inset 0 2px 0 rgba(61,220,132,.9),0 0 0 1px rgba(61,220,132,.55),0 0 26px rgba(61,220,132,.35)}
  15%{transform:translateY(-2px)}30%{transform:translateY(2px)}45%{transform:translateY(-1px)}60%{transform:translateY(0)}
  100%{box-shadow:inset 0 1px 0 rgba(255,255,255,.07),0 10px 28px rgba(0,0,0,.38)}}
@keyframes vbhit{0%{transform:skewX(-12deg) scale(1)}35%{transform:skewX(-12deg) scale(1.18);filter:brightness(1.7)}100%{transform:skewX(-12deg) scale(1)}}
@keyframes badgehit{0%{transform:scale(1);filter:brightness(1)}35%{transform:scale(1.12);filter:brightness(1.6)}100%{transform:scale(1);filter:brightness(1)}}
@media (prefers-reduced-motion:reduce){.pc{animation:none}.dock{transition:none}
  .plate.fx-yes,.plate.fx-yes .pl-bg::after,.plate.fx-yes .face,.plate.fx-yes .wbar i,.plate.fx-no .face,.verdict.fx-deal,.verdict.fx-deal .badge.ok,.vbadge.fx-deal{animation:none}
  .wbar i{transition:none}}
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
// 隊徽：載不到（離線／CDN 被擋）時換成暗金屬斜切徽章＋縮寫，不留空洞
const OFF="this.parentNode.classList.add('off');this.remove()";
const logoSrc=a=>`${CDN}logos/nba/${TID[a]}/primary/L/logo.svg`;
const logo=(a,cls='')=>`<span class="crest ${cls}${TID[a]?'':' off'}">${TID[a]?`<img alt="" loading="lazy" src="${logoSrc(a)}" onerror="${OFF}">`:''}<b>${esc(a)}</b></span>`;
const wmark=a=>`<span class="wm${TID[a]?'':' off'}" aria-hidden="true">${TID[a]?`<img alt="" src="${logoSrc(a)}" onerror="${OFF}">`:''}<b>${esc(a)}</b></span>`;
// 頭像：載不到時顯示姓名縮寫
const initials=n=>String(n||'').split(/[\s\-]+/).filter(w=>/^[A-Za-z\u00C0-\u024F]/.test(w)&&!/^(Jr|Sr|II|III|IV)\.?$/i.test(w)).map(w=>w[0].toUpperCase()).slice(0,2).join('')||'?';
const head=p=>`<img alt="" src="${CDN}headshots/nba/latest/260x190/${p.id}.png" onerror="this.parentNode.classList.add('noimg');this.remove()"><i class="ini">${esc(initials(p.name))}</i>`;
// 總管表情（自製 SVG）
const FACE={
  yes:`<path class="ft" d="M9.5 11.6q2-1.9 4 0M18.5 11.6q2-1.9 4 0"/><circle class="fe" cx="11.5" cy="14.2" r="1.5"/><circle class="fe" cx="20.5" cy="14.2" r="1.5"/><path class="ft" d="M10.2 19.2q5.8 5.6 11.6 0"/>`,
  maybe:`<path class="ft" d="M9.8 11.8h3.6M18.6 11.8h3.6"/><circle class="fe" cx="11.6" cy="14.6" r="1.4"/><circle class="fe" cx="20.4" cy="14.6" r="1.4"/><path class="ft" d="M11.5 21h9"/>`,
  no:`<path class="ft" d="M9.2 10.4l4.4 2.2M22.8 10.4l-4.4 2.2"/><circle class="fe" cx="11.8" cy="15.2" r="1.4"/><circle class="fe" cx="20.2" cy="15.2" r="1.4"/><path class="ft" d="M11 22.2q5-3.6 10 0"/>`,
};
const face=lv=>`<svg class="face ${lv}" viewBox="0 0 32 32" aria-hidden="true"><circle class="rim" cx="16" cy="16" r="14.6"/>${FACE[lv]||FACE.maybe}</svg>`;
// 狀態轉變特效：只在同組對戰、判定真的改變那一次 render 掛上 fx-*
let fxPrev={key:null, willA:null, willB:null, deal:false}, fx={A:'', B:'', deal:false};
function computeFx(r){
  const key = st.teamA+'|'+st.teamB;
  const cur = {key, willA:r?r.willA.level:null, willB:r?r.willB.level:null, deal:!!(r&&r.ok&&r.willA.level==='yes'&&r.willB.level==='yes')};
  fx = {A:'', B:'', deal:false};
  if(fxPrev.key===key){
    for(const s of ['A','B']){ const p=fxPrev['will'+s], c=cur['will'+s];
      if(c==='yes' && p!=='yes') fx[s]='fx-yes'; else if(c==='no' && p!=='no') fx[s]='fx-no'; }
    fx.deal = cur.deal && !fxPrev.deal;
  }
  fxPrev = cur;
}

const POS_ZH={G:'後衛',W:'側翼',B:'內線'};
const ATTR_ZH={outside:'外線',inside:'內線',handle:'持球',play:'組織',perim:'外防',rim:'護框',reb:'籃板'};
const CAP_ZH={'Cap Space':'低於薪資上限','Over Cap':'超過薪資上限','Tax':'超過奢侈稅線','1st Apron':'超過第一土豪線','2nd Apron':'超過第二土豪線'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmtM=v=>(v<0?'-':'')+'$'+(Math.abs(v)/1e6).toFixed(1)+'M';
const sgn=(v,d=1)=>(v>0?'+':v<0?'−':'±')+Math.abs(v).toFixed(d);
const tier=v=>v>=100?'t6':v>=90?'t4':v>=80?'t3':v>=70?'t2':'t1';
const ovc=v=>v>=85?'ovh':'ovl';   // 交易機減色：總評只分「純白粗體／灰白」兩階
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
  // 第二土豪線禁止打包：打包送出多人後，交易後總薪資仍在第二土豪線以上，才不能換更高薪的球員（降到線下就放行）
  const hiOut = outP.length ? outP.reduce((a,b)=>b.sal>a.sal?b:a) : null;
  const hiIn = inP.length ? inP.reduce((a,b)=>b.sal>a.sal?b:a) : null;
  if(postPay >= cba.apron2 && outP.length >= 2 && hiIn && hiIn.sal > hiOut.sal){
    salOk = false;
    salMsg = `${abbr} 交易後總薪資 ${fmtM(postPay)} 仍超第二土豪線（${fmtM(cba.apron2)}），不能打包多人換取更高薪的 ${hiIn.name}（${fmtM(hiIn.sal)} > ${hiOut.name} ${fmtM(hiOut.sal)}）`;
    salFix = `${abbr} 改成一換一、換薪水不高於 ${fmtM(hiOut.sal)} 的球員，或讓交易後總薪資降到第二土豪線以下（還差 ${fmtM(postPay - cba.apron2 + 1)}）`;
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
  if(gap < 1.2) return [];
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

/* 重建隊：預測勝場不到 38 場，且目前勝率不到 45%（剛開季或傷兵導致預測偏低的勝率隊不算） */
function isRebuilding(t){
  const gp = (t.w||0) + (t.l||0);
  const winPct = gp ? (t.w||0) / gp : 0.5;
  return (t.predWins ?? 41) < 38 && winPct < 0.45;
}

/* 不賣頭號球星：非重建隊送出隊上總評前 2 名，換回的最佳球員總評又低 5 分以上，直接不會同意（2026-12-15） */
function starVeto(abbr, outP, inP){
  const t = D.teams[abbr];
  if(isRebuilding(t) || !outP.length) return null;
  const top2 = [...(t.players||[])].sort((a,b)=>b.ovr-a.ovr||b.mpg-a.mpg).slice(0,2);
  const star = outP.filter(p=>top2.some(x=>x.id===p.id)).sort((a,b)=>b.ovr-a.ovr)[0];
  if(!star) return null;
  const bestIn = inP.length ? Math.max(...inP.map(p=>p.ovr)) : 0;
  return bestIn < star.ovr - 5 - 1e-6 ? star : null;   // 1e-6：避免 64.4−5=59.400000000000006 這類浮點誤差在剛好低 5 分時誤擋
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
  // 籤的價值已算進交易價值淨值（tradeWill 第 1 項），這裡只給重建隊一點「想要籤」的額外動機，其他球隊只列理由不加分（2026-12-15）
  const netPkTv = inPk.reduce((s,x)=>s+x.tv,0) - outPk.reduce((s,x)=>s+x.tv,0);
  if(netPkTv >= 2.5){
    const inR1 = inPk.filter(x=>x.round===1).length, inR2 = inPk.filter(x=>x.round===2).length;
    if(isRebuilding(t)) score += Math.min(10, netPkTv * 0.25);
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

/* 綜合意願：以 tradeMotives 的正面動機為底，再扣價值吃虧、戰力退步、多付薪資／越線，給出「會同意／考慮中／不會同意」＋一句理由。
   判定面板與自動配對用同一套，避免兩套標準打架。 */
function tradeWill(abbr, ev, outP, inP, outPk, inPk){
  const t = D.teams[abbr], cba = D.cba;
  const mot = tradeMotives(abbr, ev, outP, inP, outPk, inPk);
  let s = mot.score;
  // 1. 交易價值淨值：差 3 分內算持平，吃虧超過 3 分開始扣
  s += ev.netTv >= 0 ? Math.min(ev.netTv, 20) * 0.8 : -Math.max(0, -ev.netTv - 3) * 1.8;
  // 2. 球隊實力退步（重建隊比較不在意）
  const rebuilding = isRebuilding(t);
  if(ev.dOvr < -0.2) s -= (-ev.dOvr) * (rebuilding ? 4 : 9);
  // 3. 多付薪資、被推過稅線／土豪線
  if(ev.netSal >= 2_000_000){
    const pr = ev.postPay >= cba.apron2 ? 1.6 : ev.postPay >= cba.apron1 ? 1.2 : ev.postPay >= cba.tax ? 0.8 : 0.25;
    s -= ev.netSal / 1e6 * pr;
  }
  if(t.payroll < cba.apron2 && ev.postPay >= cba.apron2) s -= 8;
  else if(t.payroll < cba.apron1 && ev.postPay >= cba.apron1) s -= 5;
  else if(t.payroll < cba.tax && ev.postPay >= cba.tax) s -= 3;
  const veto = starVeto(abbr, outP, inP);
  if(veto) s = Math.min(s, -12);
  const level = s >= 6 ? 'yes' : s >= -4 ? 'maybe' : 'no';
  // 理由：總評、薪資、價值，再補一個動機（補短板、收選秀權、年輕化、清長約）
  const bits = [];
  if(veto) bits.push(`不賣頭號球星 ${veto.name}`);
  if(Math.abs(ev.dOvr) >= 0.1) bits.push(`總評 ${sgn(ev.dOvr)}`);
  if(ev.netSal <= -1_000_000) bits.push(`省 ${fmtM(-ev.netSal)}`);
  else if(ev.netSal >= 1_000_000) bits.push(`多付 ${fmtM(ev.netSal)}`);
  bits.push(Math.abs(ev.netTv) <= 3 ? '價值持平' : ev.netTv > 0 ? `價值多賺 ${f1(ev.netTv)}` : `價值少 ${f1(-ev.netTv)}`);
  const extra = mot.tags.find(x=>!/^總評|^省薪/.test(x));
  if(extra) bits.push(extra.replace(/省\$[\d.]+M/,'').trim());
  return {level, score:s, label:{yes:'會同意',maybe:'考慮中',no:'不會同意'}[level], why: bits.join(' · '), mot};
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
      if(st.amPicks && Math.abs(diff) >= 1.2){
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
      // 和判定面板同一套意願：帶入交易機後任何一方會顯示「不會同意」的方案不推
      if(tradeWill(aAbbr, evA, aOutP, bOutP, allAPk, bOutPk).level==='no' || tradeWill(bAbbr, evB, bOutP, aOutP, bOutPk, allAPk).level==='no') continue;
      // 額外硬防線：若兩邊 OVR 都沒升且都沒省到顯著薪資也沒淨拿選秀權，淘汰
      const anyOvrUp = evA.dOvr >= 0.3 || evB.dOvr >= 0.3;
      const anyCapSave = evA.netSal <= -4_000_000 || evB.netSal <= -4_000_000;
      const netPkMove = Math.abs(bOutPk.reduce((s,x)=>s+x.tv,0) - allAPk.reduce((s,x)=>s+x.tv,0));
      if(!anyOvrUp && !anyCapSave && netPkMove < 2.5) continue;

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
function plate(side, r){
  const abbr = side==='A'?st.teamA:st.teamB, t = D.teams[abbr], other = side==='A'?st.teamB:st.teamA;
  const open = st.picker===side;
  const pop = open ? `<div class="tpop" role="dialog" aria-label="選擇球隊"><div class="tpop-t">選一支球隊</div><div class="tgrid">${
    Object.keys(D.teams).sort().map(k=>`<button type="button" data-set-team="${side}:${k}" aria-pressed="${k===abbr}"${k===other?' disabled':''}>${logo(k,'')}${k}</button>`).join('')
  }</div></div>` : '';
  // 有勾選時：意願（會同意／考慮中／不會同意＋一句理由＋同起點細條）取代「最缺」那行
  const w = r ? (side==='A'?r.willA:r.willB) : null;
  const fill = w ? Math.max(6, Math.min(100, Math.round((w.score + 16) / 32 * 100))) : 0;
  const info = w
    ? `<div class="pl-will ${w.level}">${face(w.level)}<div class="wm2"><div class="wl"><b>${w.label}</b><span>${esc(w.why)}</span></div><div class="wbar" role="img" aria-label="意願 ${w.label}"><i style="width:${fill}%"></i></div></div></div>`
    : `<div class="pl-need">最缺 <b>${t.needs.attrs.map(k=>ATTR_ZH[k]).join('、')}</b>　位置最弱 <b>${POS_ZH[t.needs.pos]}</b></div>`;
  return `<div class="plate${w?' '+w.level:''}${fx[side]?' '+fx[side]:''}">
    <span class="pl-bg">${wmark(abbr)}</span>
    ${logo(abbr,'lg')}
    <div class="pl-tx">
      <div class="pl-ab">${abbr}<small>${esc(t.zh)} ${t.w}-${t.l}</small></div>
      <div class="pl-meta"><span>總評<b>${f1(t.ovr)}</b></span><span>總薪資<b>${fmtM(t.payroll)}</b></span><span>${CAP_ZH[t.capTier]||esc(t.capTier)}</span></div>
      ${info}
    </div>
    <button type="button" class="pl-sw" data-picker="${side}" aria-expanded="${open}">換隊 ▾</button>
    ${pop}
  </div>`;
}

function slip(side){
  const s = sel(side);
  const sal = s.p.reduce((a,p)=>a+p.sal,0), tv = s.p.reduce((a,p)=>a+p.tv,0)+s.k.reduce((a,x)=>a+x.tv,0);
  const cards = [
    ...s.p.map(p=>`<div class="pc">
      <span class="hs">${head(p)}</span>
      <span class="nm"><b>${esc(p.name)}</b><small><span class="pos">${p.pos}</span>${fmtM(p.sal)} · 剩 ${p.yrs} 年</small></span>
      <span class="st"><b class="${ovc(p.ovr)}">${f1(p.ovr)}</b><small>總評</small></span>
      <span class="st"><b class="ovl">${f1(p.tv)}</b><small>價值</small></span>
      <button type="button" class="x" data-rm-p="${side}:${p.id}" aria-label="移除 ${esc(p.name)}">×</button>
    </div>`),
    ...s.k.map(pk=>`<div class="pc pk r${pk.round}">
      <span class="hs pk">${pk.year}</span>
      <span class="nm"><b>${pkName(pk)}</b><small>${esc(pkSub(pk))}</small></span>
      <span class="st"></span>
      <span class="st"><b class="ovl">${f1(pk.tv)}</b><small>價值</small></span>
      <button type="button" class="x" data-rm-pk="${side}:${pk.id}" aria-label="移除 ${pkName(pk)}">×</button>
    </div>`)];
  return `<div class="slip">
    <div class="slip-hd"><span class="ttl">${s.abbr} 送出</span><span class="slip-sum">年薪<b>${fmtM(sal)}</b> · 價值<b>${f1(tv)}</b></span></div>
    ${cards.length ? cards.join('') : `<div class="slot-empty">從下方 ${s.abbr} 名單點球員或選秀權</div>`}
  </div>`;
}

function evalBoth(){
  const A = sel('A'), B = sel('B');
  if(!(A.p.length+A.k.length+B.p.length+B.k.length)) return null;
  const evA = evaluateSide(st.teamA, A.p, B.p, A.k, B.k), evB = evaluateSide(st.teamB, B.p, A.p, B.k, A.k);
  const willA = tradeWill(st.teamA, evA, A.p, B.p, A.k, B.k), willB = tradeWill(st.teamB, evB, B.p, A.p, B.k, A.k);
  return {evA, evB, willA, willB, ok: evA.allOk && evB.allOk, diff: evA.netTv};
}
const capLabel = pay => { const c = D.cba;
  return pay >= c.apron2 ? '超二線' : pay >= c.apron1 ? '超一線' : pay >= c.tax ? '超稅線' : pay >= c.cap ? '超上限' : '上限以下'; };

function verdict(r){
  if(!r) return '';   // 2026-12-17 使用者：拿掉「怎麼玩」說明框
  const {evA, evB} = r;
  // 上段：成交判定＋薪資流向；只列不通過或有警告的項目
  const flow = ev => `<span>${ev.abbr} 送 <b>${fmtM(ev.outSal)}</b> → 收 <b>${fmtM(ev.inSal)}</b>（${ev.netSal<0?'省':ev.netSal>0?'增':'持平'}${ev.netSal?' <b>'+fmtM(Math.abs(ev.netSal))+'</b>':''}）</span>`;
  const issues = [evA, evB].flatMap(ev => [
    !ev.salOk && {cls:'', k:'薪資', msg:ev.salMsg, fix:ev.salFix},
    (!ev.rosOk || ev.rosWarn) && {cls:ev.rosOk?'warn':'', k:'人數', msg:`${ev.abbr} ${ev.rosMsg}`, fix:ev.rosFix},
    !ev.stpOk && {cls:'', k:'選秀權', msg:`${ev.abbr} ${ev.stpMsg}`, fix:ev.stpFix},
  ].filter(Boolean));
  const iss = issues.length ? `<ul class="v-iss">${issues.map(x=>`<li class="${x.cls}"><b>${x.k}：</b>${esc(x.msg)}${x.fix?`<small>改法：${esc(x.fix)}</small>`:''}</li>`).join('')}</ul>` : '';
  // 下段：一行三個純字級 KPI＋顯著補強／變弱（|Δ| ≥ 0.8，各最多 3 項）
  const imp = ev => {
    const t = D.teams[ev.abbr], nOvr = t.ovr + ev.dOvr;
    const ent = Object.entries(ev.dAttrs);
    const ups = ent.filter(([,v])=>v>=0.8).sort((a,b)=>b[1]-a[1]).slice(0,3);
    const dns = ent.filter(([,v])=>v<=-0.8).sort((a,b)=>a[1]-b[1]).slice(0,3);
    const tag = cls => ([k,v]) => `<span class="t ${cls}">${ATTR_ZH[k]}<b>${sgn(v)}</b></span>`;
    const att = ups.length || dns.length
      ? `${ups.length?`<span class="h up">▲ 補強</span>${ups.map(tag('up')).join('')}`:''}${dns.length?`<span class="h dn">▼ 變弱</span>${dns.map(tag('dn')).join('')}`:''}`
      : `<span class="att-n">各項能力幾乎不變</span>`;
    return `<div class="imp">
      <div class="imp-hd">${ev.abbr} 交易後</div>
      <div class="kl">
        <span><small>總評</small><b><span class="fr">${f1(t.ovr)} →</span> ${f1(nOvr)}</b><em>${sgn(ev.dOvr)}</em></span>
        <span><small>價值</small><b>${f1(ev.inTv)}</b><em>${sgn(ev.netTv)}</em></span>
        <span><small>薪資</small><b>${fmtM(ev.postPay)}</b><em class="sm">${capLabel(ev.postPay)}</em></span>
      </div>
      <div class="att">${att}</div>
    </div>`;
  };
  return `<section class="verdict ${r.ok?'ok':'bad'}${fx.deal?' fx-deal':''}" id="verdict">
    <div class="v-l">
      <div class="v-deal"><span class="badge ${r.ok?'ok':'bad'}">${r.ok?'可以成交':'還不能成交'}</span><div class="flow">${flow(evA)}<span class="sep">｜</span>${flow(evB)}</div>${issues.length?'':'<span class="v-ok">薪資、人數、選秀權都符合規定</span>'}</div>
      ${iss}
    </div>
    <div class="v-l"><div class="v-2 imps">${imp(evA)}${imp(evB)}</div></div>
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
    <div class="dm"><span class="${r.willA.level}">${st.teamA}<b>${r.willA.label}</b></span><span class="${r.willB.level}">${st.teamB}<b>${r.willB.label}</b></span></div>
    <span class="dc"><button type="button" class="btn sm ghost more" data-act="to-verdict">看細節</button><button type="button" class="btn sm ghost" data-act="clear-all">清空</button></span>
  </div>`;
}

function roster(side){
  const abbr = side==='A'?st.teamA:st.teamB, t = D.teams[abbr], tab = side==='A'?st.tabA:st.tabB;
  const P = side==='A'?st.aPlayers:st.bPlayers, K = side==='A'?st.aPicks:st.bPicks;
  let rows;
  if(tab==='players'){
    rows = `<div class="colh"><span></span><span></span><span>球員</span><span class="r">總評</span><span class="r">年薪</span><span class="r">價值</span></div>` +
      t.players.map(p=>{
        const on = P.has(p.id), b = p.tvBreak||{};
        const tip = `價值 ${f1(p.tv)} ＝ 實力 ${b.talent} ${sgn(b.age||0)}（年齡）${sgn(b.contract||0)}（合約，合理年薪約 $${b.fairM}M）`;
        return `<button type="button" class="pr${on?' sel':''}" data-tog-p="${side}:${p.id}" aria-pressed="${on}" title="${esc(tip)}">
          <span class="ck">${on?'✓':'+'}</span><span class="hs">${head(p)}</span>
          <span class="nm"><b>${esc(p.name)}</b><small><span class="pos">${p.pos}</span>${Math.floor(p.age)} 歲 · 每場 ${f1(p.mpg)} 分鐘</small></span>
          <span class="ov ${ovc(p.ovr)}">${f1(p.ovr)}</span>
          <span class="sal">${fmtM(p.sal)}<small>剩 ${p.yrs} 年${p.salEst?'（估）':''}</small></span>
          <span class="val${p.tv<0?' mu':''}">${f1(p.tv)}</span>
        </button>`;}).join('');
  } else {
    const all = [...t.picks.firsts, ...t.picks.seconds];
    rows = `<div class="colh"><span></span><span></span><span>選秀權</span><span class="r"></span><span class="r"></span><span class="r">價值</span></div>` +
      (all.map(pk=>{
        const on = K.has(pk.id);
        return `<button type="button" class="pr r${pk.round}${on?' sel':''}" data-tog-pk="${side}:${pk.id}" aria-pressed="${on}">
          <span class="ck">${on?'✓':'+'}</span><span class="hs pk">${pk.round===1?'R1':'R2'}</span>
          <span class="nm"><b>${pkName(pk)}</b><small>${esc(pkSub(pk))}</small></span>
          <span></span><span></span><span class="val">${f1(pk.tv)}</span>
        </button>`;}).join('') || '<div class="hint" style="padding:16px">沒有可交易的選秀權</div>');
  }
  const act = st.mobSide===side;
  return `<div class="ros${act?' act':''}">
    <div class="ros-hd"><span class="ttl">${abbr} 名單</span>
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

const featKey = ft => 'trade.hideFeat.'+ft.date+'.'+ft.teamA+ft.teamB;   // 換新的焦點交易就再出現
const featHidden = ft => { try{ return localStorage.getItem(featKey(ft))==='1'; }catch(e){ return false; } };
function renderSim(){
  const ft = D.featuredTrade;
  const banner = snap ? `<div class="banner"><span class="kick">交易前</span><span class="bt">現在顯示 ${esc(ft.date)} 交易前的 ${ft.teamA}、${ft.teamB} 陣容<small>可以自由調整條件，看換成別的會怎樣</small></span><button type="button" class="btn sm" data-act="unrewind">回到現在的陣容</button></div>`
    : ft && !featHidden(ft) ? `<div class="banner"><span class="kick">本週大交易</span><span class="bt">${esc(ft.subtitle||ft.title)}<small>${esc(ft.date)} · ${esc(D.teams[ft.teamA]?.zh||ft.teamA)}和${esc(D.teams[ft.teamB]?.zh||ft.teamB)}</small></span><button type="button" class="btn sm" data-act="load-feat">帶入交易機</button><button type="button" class="btn sm ghost" data-sub-go="review">看拆解</button><button type="button" class="x" data-act="hide-feat" aria-label="關閉">×</button></div>` : '';
  const r = evalBoth();
  computeFx(r);
  const hot = r && r.ok && r.willA.level==='yes' && r.willB.level==='yes';
  return banner + `
    <div class="vs">${plate('A', r)}<div class="vs-mid"><span class="vbadge${hot?' hot':''}${fx.deal?' fx-deal':''}"><span>VS</span></span></div>${plate('B', r)}</div>
    <div class="slips">${slip('A')}<div class="arr"><span class="vbadge sm${hot?' hot':''}"><span>⇄</span></span></div>${slip('B')}</div>
    ${verdict(r)}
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
  const pRow = p => `<div class="pc"><span class="hs">${head(p)}</span><span class="nm"><b>${esc(p.name)}</b><small><span class="pos">${p.pos}</span>${Math.floor(p.age)} 歲 · ${fmtM(p.sal)} 剩 ${p.yrs} 年</small></span><span class="st"><b class="${ovc(p.ovr)}">${f1(p.ovr)}</b><small>總評</small></span><span class="st"><b class="ovl">${f1(p.tv)}</b><small>價值</small></span><span></span></div>`;
  const kRow = pk => `<div class="pc pk r${pk.round}"><span class="hs pk">${pk.year}</span><span class="nm"><b>${pkName(pk)}</b><small>${esc(pkSub(pk))}</small></span><span class="st"></span><span class="st"><b class="ovl">${f1(pk.tv)}</b><small>價值</small></span><span></span></div>`;
  const side = (abbr, zh, items, tv, sal) => `<div class="ft-side"><div class="sh"><span class="ttl">${zh} 拿到</span><span class="slip-sum">價值<b>${f1(tv)}</b> · 年薪<b>${fmtM(sal)}</b></span></div>${items}</div>`;
  const m = bPs[0], mu = aPs[0], mann = bPs[1];
  return `<div class="ft">
    <div class="sec-hd"><h2><span class="kick">${esc(ft.date)}</span>${esc(ft.title)}</h2><button type="button" class="btn pri" data-act="load-feat">帶入交易機自己調</button></div>
    <div class="ft-g">
      ${side(B, zB, aPs.map(pRow).join(''), aTv, aSal)}
      <div class="ft-mid"><small>價值差</small><b>${f1(Math.abs(diff))}</b><span>${win}</span><small>薪資差 ${fmtM(Math.abs(aSal-bSal))}，符合規定</small></div>
      ${side(A, zA, bPs.map(pRow).join('') + bPks.map(kRow).join(''), bTv, bSal)}
    </div>
    ${m&&mu ? `<ul class="pts">
      <li><b>即戰力</b><span>${esc(m.name)}（總評 ${f1(m.ovr)}）和 ${esc(mu.name)}（${f1(mu.ovr)}）差不多。</span></li>
      <li><b>合約</b><span>${esc(m.name)} 年薪 ${fmtM(m.sal)} 只剩 ${m.yrs} 年（到期租借約，有離隊或被迫頂薪續約風險）、大 ${Math.round(m.age-mu.age)} 歲；${esc(mu.name)} 還有 ${mu.yrs} 年中價核心合約，價值明顯更高（${f1(mu.tv)} 對 ${f1(m.tv)}）。</span></li>
      <li><b>選秀權與薪資</b><span>${zB}送出的 ${bPks.filter(x=>x.round===1).length} 支首輪都是受保護／三隊最差的末段首輪，加上 ${bPks.filter(x=>x.round===2).length} 支次輪合計僅 ${f1(bPkTv)}；同時甩掉 ${mann?`${esc(mann.name)} 的 ${mann.yrs} 年負資產合約（${f1(mann.tv)}）`:'長約'}，換回明年到期的薪資空間。</span></li>
      <li><b>結論</b><span>${win}${Math.abs(diff)>4?` ${f1(Math.abs(diff))}，大約一支中後段首輪`:''}。</span></li>
    </ul>` : ''}
    <details class="how"><summary>交易價值怎麼算</summary>
      <p>以球員總評當實力底分（越強加越多，明星有溢價），再加上年齡（20–24 歲加分、30 歲以上扣分）與合約（合理年薪減實際年薪，逐年累計；1 年到期約不當多年爛約重扣，但即戰力主力有租借／續約風險折價）。選秀權依預估順位換算（第 1 順位約 68、第 10 約 24、第 20 約 9.5、次輪約 1–4），越遠的年份打折，受保護與多隊最差再扣。</p>
    </details>
  </div>`;
}

function render(){
  if(!D) return;
  $$('.subtabs button').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.sub===subTab)));
  const box = $('#trBody');
  box.style.cssText = 'display:flex;flex-direction:column;gap:12px';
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
    else if(a==='hide-feat'){ try{ localStorage.setItem(featKey(D.featuredTrade),'1'); }catch(e){} render(); }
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
