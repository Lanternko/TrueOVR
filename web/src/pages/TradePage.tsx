import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  BottomSheet,
  EmptyState,
  Segment,
  Skeleton,
  TeamLogo,
} from "../components";
import { coreFile, useData } from "../lib/data";
import { route } from "../lib/navigation";
import {
  apronPay,
  crossingCost,
  willBreakdown,
  hardLimit,
  salaryTier,
  evalBoth,
  fmtM,
  tradeSalary,
  checkStepien,
  rewind,
  unrewind,
  runAutoMatch,
  selectAssets,
  type TradeData,
  type Team,
  type Player,
  type PickAsset,
  type Selection,
  type MatchOptions,
  type MatchResponse,
  type MatchResult,
  type FeaturedState,
  type Will,
  type Evaluation,
} from "../lib/trade";
import "../styles/trade.css";

const attrs: Record<string, string> = {
  outside: "外線",
  inside: "內線",
  handle: "持球",
  play: "組織",
  perim: "外防",
  rim: "護框",
  reb: "籃板",
};
const positions: Record<string, string> = { G: "後衛", W: "側翼", B: "長人" };
const motives = {
  upgrade: "提升戰力",
  needs: "補強短板",
  savings: "節省薪資",
  picks: "累積選秀權",
  youth: "年輕化",
  contract: "清理合約",
};
type Asset = Player | PickAsset;
type Side = { team: Team; assets: Asset[] };
type Pair = [Side, Side];
type Sheet = "teams" | "assets" | "details" | "match";
const ids = (xs: Asset[]) => xs.map((x) => x.id);
const name = (x: Asset) =>
  "name" in x
    ? x.name
    : x.year +
      " " +
      (x.round === 1 ? "首輪" : "次輪") +
      " " +
      (x.sourceLabel ?? x.orig ??
        x.id.split("-").slice(2).join("-"));
const zh = (t: Team) => (t as Team & { zh?: string }).zh ?? t.abbr;
const record = (t: Team) => (t.w ?? "–") + " 勝 " + (t.l ?? "–") + " 敗";
const delta = (v: number) => (v > 0 ? "+" : "") + v.toFixed(1);
const tone = (v: number) => (v > 0 ? "tr-up" : v < 0 ? "tr-down" : "");
const needs = (t: Team) =>
  [
    positions[t.needs?.pos ?? ""],
    ...(t.needs?.attrs ?? []).map((k) => attrs[k]),
  ]
    .filter(Boolean)
    .join(" · ") || "—";
function selection([a, b]: Pair): Selection {
  const players = (s: Side) => ids(s.assets.filter((x) => "name" in x));
  const picks = (s: Side) => ids(s.assets.filter((x) => "year" in x));
  return {
    teamA: a.team.abbr,
    teamB: b.team.abbr,
    aPlayers: players(a),
    bPlayers: players(b),
    aPicks: picks(a),
    bPicks: picks(b),
  };
}
function fromSelection(d: TradeData, s: Selection): Pair {
  const side = (
    abbr: string,
    players: Iterable<string>,
    picks: Iterable<string>,
  ) => {
    const { p, k } = selectAssets(d, abbr, players, picks);
    return { team: d.teams[abbr], assets: [...p, ...k] };
  };
  return [
    side(s.teamA, s.aPlayers, s.aPicks),
    side(s.teamB, s.bPlayers, s.bPicks),
  ];
}
function initial(d: TradeData, abbr: string): Pair {
  const teams = Object.values(d.teams);
  const a = d.teams[abbr] ?? d.teams.LAL ?? teams[0];
  const b =
    teams.find((t) => t.abbr === "BOS" && t !== a) ??
    teams.find((t) => t !== a)!;
  return [
    { team: a, assets: [] },
    { team: b, assets: [] },
  ];
}
function Ovr({ v }: { v: number }) {
  return <b className={v >= 85 ? "tr-high" : "tr-low"}>{v.toFixed(1)}</b>;
}
function PlayerInfo({ x }: { x: Asset }) {
  return "name" in x ? (
    <a className="tr-info" aria-label={x.name + " 球員頁"} href={"/players/" + x.id + "/"}>
      <svg aria-hidden viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round">
        <circle cx="12" cy="12" r="9" />
        <path d="M12 11v5M12 7.5v.2" />
      </svg>
    </a>
  ) : null;
}
function AssetName({ x }: { x: Asset }) {
  return "name" in x ? (
    <a className="tr-name" href={"/players/" + x.id + "/"}>
      {x.name}
    </a>
  ) : (
    <span className="tr-name">{name(x)}</span>
  );
}
function AssetPicker({
  data, incoming,
  side,
  toggle,
  close,
}: {
  side: Side;
  toggle: (x: Asset) => void;
  data: TradeData;
  incoming: Asset[];
  close?: () => void;
}) {
  const [kind, setKind] = useState("players"),
    [query, setQuery] = useState("");
  const { team, assets } = side;
  const pool: Asset[] =
    kind === "players"
      ? team.players
      : [...team.picks.firsts, ...team.picks.seconds];
  const selected = new Set(ids(assets));
  const received = incoming.filter((x): x is PickAsset => "year" in x);
  function pickNote(x: PickAsset) {
    if (x.locked) return "鎖定 · " + x.locked;
    if (x.round !== 1) return "";
    const check = checkStepien(data, team.abbr, new Set([...selected, x.id]), received);
    return check.code === "consecutive" ? `需保留或收回 ${check.year} 或 ${check.year + 1} 首輪` : "";
  }
  const items = pool.filter((x) =>
    (name(x) + ("year" in x ? " " + (x.prot ?? "") : "")).toLowerCase().includes(query.trim().toLowerCase()),
  );
  return (
    <div className="tr-picker">
      <Segment
        items={{ players: "球員", picks: "選秀權" }}
        value={kind}
        onChange={(k) => {
          setKind(k);
          setQuery("");
        }}
      />
      <input
        type="search"
        aria-label="搜尋資產"
        placeholder={kind === "players" ? "搜尋球員" : "搜尋年份或原球隊"}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <div className="tr-list">
        {kind === "picks" && data.picksAsOf && <small className="tr-pick-date">選秀權更新 {data.picksAsOf} · 互換權不另計一枚</small>}
        {kind === "picks" && !!team.picks.outgoing?.length && (
          <details className="tr-owed">
            <summary>已送出與沒收的籤（{team.picks.outgoing.length}）</summary>
            {team.picks.outgoing.map(p => <p key={p.year + "-" + p.round}>
              {p.year} {p.round === 1 ? "首輪" : "次輪"} · {p.note}
              {p.prot && <small>{p.prot}</small>}
            </p>)}
          </details>
        )}
        {items.map((x) => (
          <div key={x.id} className="tr-option">
            <label>
              <span className="tr-name">
                {name(x)}
                {"year" in x ? (
                  <>
                    <small>{x.prot || (x.orig === team.abbr ? "自有" : "無保護")}</small>
                    <small>{pickNote(x)}</small>
                  </>
                ) : (
                  <small>
                    {positions[x.pg]} · {x.twoWay ? "雙向 · 不配薪" : (x.salEst ? "估 " : "") + fmtM(x.sal) + " · " + x.yrs + " 年"}
                  </small>
                )}
              </span>
              {"name" in x && <span className="tr-figure"><small>OVR</small><Ovr v={x.ovr} /></span>}
              <span className="tr-figure"><small>價值</small>{x.tv}</span>
              <input
                type="checkbox"
                aria-label={"選取 " + name(x)}
                disabled={"year" in x && !!x.locked}
                checked={assets.includes(x)}
                onChange={() => toggle(x)}
              />
            </label>
            <PlayerInfo x={x} />
          </div>
        ))}
        {!items.length && <EmptyState>找不到資產</EmptyState>}
      </div>
      {close && (
        <button className="tr-action" onClick={close}>
          完成 · 已選 {assets.length} 項
        </button>
      )}
    </div>
  );
}
function Card({
  team,
  will,
  open,
  logo,
}: {
  team: Team;
  will?: Will;
  open: () => void;
  logo: string;
}) {
  return (
    <button
      className="tr-card"
      onClick={open}
      aria-label={"更換球隊 " + zh(team) + (will ? " " + will.label : "")}
    >
      <span className="tr-line">
        <TeamLogo abbr={team.abbr} id={logo} size={36} />
        <span>
          <strong>{zh(team)} ⌄</strong>
          <small>
            {team.abbr} · <Ovr v={team.ovr} />
          </small>
        </span>
      </span>
      {will ? (
        <span className={will.level === "yes" ? "tr-up" : ""}>
          {will.label}
          <small>{will.vetoId ? "核心球員否決" : will.level === "yes" ? "已達同意門檻" : `距同意差 ${(Math.ceil((6 - will.score) * 10) / 10).toFixed(1)} 分`}</small>
        </span>
      ) : (
        <span>
          <small>{record(team)}</small>
          {team.twoWayCount != null && <small className="tr-slots">標準 {team.rosterCount}/15 · 雙向 {team.twoWayCount}/3</small>}
        </span>
      )}
    </button>
  );
}
function Outgoing({
  side,
  remove,
  add,
}: {
  side: Side;
  remove?: (x: Asset) => void;
  add?: () => void;
}) {
  return (
    <div className="tr-out">
      <div className="tr-line">
        <b>{side.team.abbr} 送出</b>
        <small>
          {fmtM(side.assets.reduce((v, x) => v + ("sal" in x ? tradeSalary(x) : 0), 0))}
        </small>
      </div>
      {add && !side.assets.length && <small className="tr-empty">從下方名單勾選球員或選秀權</small>}
      {side.assets.map((x) => (
        <div className="tr-asset" key={x.id}>
          <button className="tr-remove" disabled={!remove} aria-label={"移除 " + name(x)} onClick={() => remove?.(x)}>
            <span className="tr-name">{name(x)}</span>
            <small>{"sal" in x ? x.twoWay ? "雙向" : (x.salEst ? "估 " : "") + fmtM(x.sal) : "價值 " + x.tv}</small>
            {remove && <span>×</span>}
          </button>
          <PlayerInfo x={x} />
        </div>
      ))}
      {add && (
        <button className="tr-add" onClick={add}>
          ＋ 加入資產
        </button>
      )}
    </div>
  );
}
type Verdict = ReturnType<typeof evalBoth>;
function feedback(e: Evaluation, w: Will, crossed: boolean) {
  if (w.vetoId) return "改送非核心球員，或換回總評差距小於 5 的球員";
  if (w.level === "yes") return "";
  if (crossed) return "降低收進薪資，留在原本的薪資線內";
  if (e.netTv < -3) return "請對方加送球員或選秀權";
  if (e.dOvr < -0.2) return "換回更強的輪替球員";
  if (e.netSal >= 2_000_000) return "降低收進薪資";
  return "改換能補強弱項的球員";
}
function Impact({ pair, result, data }: { pair: Pair; result: Verdict; data: TradeData }) {
  return (
    <div className="tr-impact">
      {pair.map(({ team: t }, i) => {
        const e = i ? result?.evB : result?.evA;
        const w = i ? result?.willB : result?.willA;
        const pay = e?.postPay ?? t.payroll;
        const tier = salaryTier(t, data.cba, pay);
        const line = ["薪資上限內", "奢侈稅線內", "奢侈稅線", "第一土豪線", "第二土豪線"][tier];
        const cost = crossingCost(t, data.cba, pay);
        const penalty = cost ? line + "，意願 −" + cost + " 分" : "";
        const limit = hardLimit(t, data.cba);
        const suggestion = e && w && feedback(e, w, !!penalty);
        return (
          <div key={t.abbr}>
            <small>{t.abbr} · {e ? "交易後" : "目前"} OVR</small>
            <strong>
              <Ovr v={t.ovr + (e?.dOvr ?? 0)} />{" "}
              {e && <span className={tone(e.dOvr)}>{delta(e.dOvr)}</span>}
            </strong>
            <small>估計總薪資</small>
            {fmtM(e?.postPay ?? t.payroll)}
            {e ? (
              <>
                <small>{(e.netSal > 0 ? "+" : "") + fmtM(e.netSal)}</small>
                <small>交易價值 {delta(e.netTv)}</small>
              </>
            ) : (
              <small>{tier >= 2 ? "超" + line : line}</small>
            )}
            {e && w && <div className="tr-reason">
              <b>{e.salOk ? "薪資配平" : e.salaryCode === "hardCap" ? "超過硬上限" : e.salaryCode === "aggregation" ? "不可合併配薪" : "薪資未配平"}</b>
              <small>收 {fmtM(e.inSal)} ／ 可收 {fmtM(e.maxIn)}</small>
              <small>{tier >= 2 ? "超" + line : line}</small>
              {apronPay(t, pay) !== pay && <small>含獎金計薪 {fmtM(apronPay(t, pay))}</small>}
              {limit != null && <small>{t.hardCap === 1 ? "第一" : "第二"}土豪線硬上限 {fmtM(limit)}</small>}
              <small>{e.rosWarn ? e.postRoster < data.cba.minRoster ? "須限期補員" : "名額待核" : e.rosOk ? "名額足夠" : "名額不足"} · 標準約 {e.postRoster}/{data.cba.maxRoster}</small>
              {!e.salOk && <p>{e.salFix}</p>}
              {(!e.rosOk || e.rosWarn) && <p>{e.rosMsg}。{e.rosFix}</p>}
              {!e.stpOk && <p>{e.stpMsg}</p>}
              <p>{w.why}</p>
              {penalty && <p className="tr-penalty">跨過{penalty}</p>}
              {suggestion && <small>{suggestion}</small>}
            </div>}
          </div>
        );
      })}
    </div>
  );
}
function Details({ data, e, w }: { data: TradeData; e: Evaluation; w: Will }) {
  const { parts } = willBreakdown(data, e.abbr, e, w.mot.score, !!w.vetoId);
  return (
    <div className="tr-details">
      <h3>
        {e.abbr} · {w.label}
      </h3>
      <p>意願 {w.score.toFixed(2)} 分 · 6 分起同意，低於 −4 分拒絕</p>
      <dl className="tr-score">
        {Object.entries(parts).filter(([, v]) => v !== 0).map(([label, points]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className={tone(points)}>{points > 0 ? "+" : ""}{points.toFixed(2)}</dd>
          </div>
        ))}
      </dl>
      <p>{w.why}</p>
      <div className="tr-motives">
        {Object.entries(motives).map(([key, label]) => (
          <span key={key}>
            {w.mot.codes.some((k) => k === key) ? "符合" : "未達"} · {label}
          </span>
        ))}
      </div>
      <p>
        送出 {fmtM(e.outSal)} · 收進 {fmtM(e.inSal)} · 可收上限 {fmtM(e.maxIn)}
      </p>
      {(
        [
          ["薪資匹配", e.salOk, e.salMsg, e.salFix],
          ["名單人數", e.rosOk, e.rosMsg, e.rosFix],
          ["連續兩年首輪限制", e.stpOk, e.stpMsg, e.stpFix],
        ] as const
      ).map(([title, ok, msg, fix]) => (
        <p key={title}>
          <b className={ok ? "tr-up" : "tr-down"}>
            {title} · {title === "名單人數" && e.rosWarn ? "有條件" : ok ? "通過" : "未通過"}
          </b>{" "}
          {msg}
          {fix && <small>{fix}</small>}
        </p>
      ))}
      <div className="tr-motives">
        {Object.entries(e.dAttrs).map(([k, v]) => (
          <span key={k}>
            {attrs[k] ?? k} <b className={tone(v)}>{delta(v)}</b>
          </span>
        ))}
      </div>
    </div>
  );
}

function Match({
  data,
  a,
  apply,
}: {
  data: TradeData;
  a: Side;
  apply: (pair: Pair) => void;
}) {
  const [pos, setPos] = useState("AUTO"),
    [need, setNeed] = useState("AUTO"),
    [picks, setPicks] = useState(true);
  const [request, start] = useState<MatchOptions>(),
    [result, setResult] = useState<MatchResult>();
  function requestMatch(amPos: string, amNeed: string, amPicks: boolean) {
    ++matchGenRef.current;
    const { teamA, aPlayers, aPicks } = selection([a, a]);
    setResult(undefined);
    start({ teamA, aPlayers, aPicks, amPos, amNeed, amPicks });
  }
  const matchGenRef = useRef(0);
  useEffect(() => {
    if (!request) return;
    const generation = ++matchGenRef.current;
    let worker: Worker | undefined,
      timer: number | undefined,
      done = false;
    const finish = (r: MatchResult) => {
      if (done || generation !== matchGenRef.current) return;
      done = true;
      worker?.terminate();
      setResult(r);
      start(undefined);
    };
    const fallback = () => {
      if (done || generation !== matchGenRef.current || timer !== undefined) return;
      worker?.terminate();
      timer = window.setTimeout(() => {
        if (generation !== matchGenRef.current) return;
        try {
          finish(runAutoMatch(data, request));
        } catch {
          finish({
            errorCode: null,
            error: "計算失敗，請重新配對。",
            items: [],
          });
        }
      }, 32);
    };
    try {
      worker = new Worker(new URL("../lib/trade/worker.ts", import.meta.url), {
        type: "module",
      });
      worker.onmessage = ({ data: r }: MessageEvent<MatchResponse>) =>
        "result" in r ? finish(r.result) : fallback();
      worker.onerror = worker.onmessageerror = fallback;
      worker.postMessage({ id: generation, data, options: request });
    } catch {
      fallback();
    }
    return () => {
      done = true;
      worker?.terminate();
      window.clearTimeout(timer);
    };
  }, [request, data]);
  return (
    <div className="tr-match">
      <p>
        {a.team.abbr} 送出 · {a.assets.map(name).join("、") || "請先加入資產"}
      </p>
      <fieldset>
        <label>
          目標位置
          <select value={pos} onChange={(e) => {
              setPos(e.target.value);
              if (request || result) requestMatch(e.target.value, need, picks);
            }}>
            {Object.entries({ AUTO: "依需求", ANY: "不限", ...positions }).map(
              ([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ),
            )}
          </select>
        </label>
        <label>
          目標能力
          <select value={need} onChange={(e) => {
              setNeed(e.target.value);
              if (request || result) requestMatch(pos, e.target.value, picks);
            }}>
            {Object.entries({ AUTO: "依需求", ...attrs }).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          <input
            type="checkbox"
            checked={picks}
            onChange={(e) => {
              setPicks(e.target.checked);
              if (request || result) requestMatch(pos, need, e.target.checked);
            }}
          />
          用選秀權補差價
        </label>
      </fieldset>
      <button
        className="tr-action"
        disabled={!a.assets.length || !!request}
        onClick={() => requestMatch(pos, need, picks)}
      >
        {request ? "計算中…" : "開始配對"}
      </button>
      <div aria-live="polite">
        {result?.error && <p>{result.error}</p>}
        {result?.items.map((c, i) => {
          const extras = [...c.extraAP, ...c.extraAPk],
            incoming = [...c.bOutP, ...c.bOutPk];
          return (
            <button
              key={i}
              className="tr-result"
              onClick={() =>
                apply([
                  { team: a.team, assets: [...a.assets, ...extras] },
                  { team: data.teams[c.bAbbr], assets: incoming },
                ])
              }
            >
              <b>
                {c.bAbbr} 送出 · {incoming.map(name).join("、")}
              </b>
              {extras.length > 0 && (
                <small>
                  {a.team.abbr} 加送 {extras.map(name).join("、")}
                </small>
              )}
              {(c.evA.rosWarn || c.evB.rosWarn) && <small>名額有條件 · 帶入後查看</small>}
              <small>
                OVR　{a.team.abbr} {delta(c.evA.dOvr)}　{c.bAbbr}{" "}
                {delta(c.evB.dOvr)}　帶入方案 →
              </small>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function Overview({
  data,
  open,
}: {
  data: TradeData;
  open: (abbr: string) => void;
}) {
  const [sort, setSort] = useState(2),
    [dir, setDir] = useState(-1),
    [expanded, expand] = useState("");
  const { cap, tax, apron1, apron2 } = data.cba;
  const lines = [cap, tax, apron1, apron2],
    labels = ["薪資上限", "奢侈稅線", "第一土豪線", "第二土豪線"];
  const tier = (t: Team) => salaryTier(t, data.cba);
  const values = (t: Team) => [
    t.abbr,
    (t.w ?? 0) / Math.max(1, (t.w ?? 0) + (t.l ?? 0)),
    t.ovr,
    t.payroll,
    tier(t),
    t.picks.firsts.length,
    needs(t),
  ];
  const teams = Object.values(data.teams).sort((a, b) => {
    const x = values(a)[sort],
      y = values(b)[sort];
    return (
      dir *
      (typeof x === "number"
        ? x - Number(y)
        : x.localeCompare(String(y), "zh-TW"))
    );
  });
  return (
    <>
      <p className="tr-lines">
        {lines.map((n, i) => (
          <span key={n}>
            {labels[i]} {fmtM(n)}
          </span>
        ))}
      </p>
      <div className="tr-scroll">
        <div className="tr-table">
          <div className="tr-cols">
            {[
              "球隊",
              "戰績",
              "OVR",
              "總薪資",
              "薪資層級",
              "首輪籤",
              "補強需求",
            ].map((v, i) => (
              <button
                key={v}
                onClick={() => {
                  setSort(i);
                  setDir(sort === i ? -dir : -1);
                }}
              >
                {v}
                {sort === i ? (dir === 1 ? " ↑" : " ↓") : ""}
              </button>
            ))}
          </div>
          {teams.map((t) => (
            <div key={t.abbr}>
              <button
                className="tr-cols"
                aria-expanded={expanded === t.abbr}
                onClick={() => expand(expanded === t.abbr ? "" : t.abbr)}
              >
                <b>
                  {t.abbr} {zh(t)}
                </b>
                <span>{record(t)}</span>
                <Ovr v={t.ovr} />
                <span>{fmtM(t.payroll)}</span>
                <span>
                  {tier(t) ? labels[tier(t) - 1] + "以上" : "薪資上限以下"}
                </span>
                <span>{t.picks.firsts.length}</span>
                <span>{needs(t)}</span>
              </button>
              {expanded === t.abbr && (
                <div className="tr-core">
                  <span>土豪線計薪 {fmtM(apronPay(t))}{t.hardCap ? " · 硬上限 " + fmtM(hardLimit(t, data.cba)!) : ""}</span>
                  <b>核心資產</b>
                  {[...t.players]
                    .sort((a, b) => b.tv - a.tv)
                    .slice(0, 3)
                    .map((x) => (
                      <div key={x.id}>
                        <AssetName x={x} /> · 價值 {x.tv}
                      </div>
                    ))}
                  <button className="tr-action" onClick={() => open(t.abbr)}>
                    以此隊開交易機
                  </button>
                  <a href={"/teams/" + t.abbr + "/"}>查看球隊頁</a>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
function Featured({
  data,
  load,
}: {
  data: TradeData;
  load: (s: FeaturedState, p: Pair) => void;
}) {
  const [state] = useState(() => rewind(data));
  const offer = state.selection;
  if (!offer) return <EmptyState>尚無焦點交易</EmptyState>;
  const p = fromSelection(state.data, offer);
  const ft = data.featuredTrade as { title?: string; date?: string };
  return (
    <section>
      <small>{ft.date}</small>
      <h2>{ft.title ?? p.map((s) => zh(s.team)).join(" ↔ ")}</h2>
      <div className="tr-feature">
        {p.map((s) => (
          <Outgoing key={s.team.abbr} side={s} />
        ))}
      </div>
      <Impact pair={p} result={evalBoth(state.data, offer)} data={state.data} />
      <button className="tr-action" onClick={() => load(state, p)}>
        帶入交易機
      </button>
    </section>
  );
}

const tradeKey = "bbac.tradeState";
function restoreTrade(original: TradeData, abbr: string) {
  let pair = initial(original, abbr);
  let history: FeaturedState | undefined;
  let tab = "sim";
  let notice: string | null = null;
  try {
    const shared = new URLSearchParams(location.search).get("offer");
    const saved = JSON.parse(shared ?? sessionStorage.getItem(tradeKey) ?? "null");
    if (saved && saved.teamA !== saved.teamB && original.teams[saved.teamA] && original.teams[saved.teamB]) {
      const snapshot = saved.rewound ? rewind(original) : undefined;
      pair = fromSelection(snapshot?.data ?? original, {
        teamA: saved.teamA, teamB: saved.teamB,
        aPlayers: saved.outA, bPlayers: saved.outB,
        aPicks: saved.picksA, bPicks: saved.picksB,
      });
      const wanted = [saved.outA, saved.picksA, saved.outB, saved.picksB];
      if (wanted.some(x => !Array.isArray(x)) ||
          wanted.reduce((n, x) => n + x.length, 0) !== pair[0].assets.length + pair[1].assets.length) {
        pair = initial(original, abbr);
        notice = "原方案含已轉隊的球員或無法交易的籤，請重新選取。";
      } else {
        history = snapshot;
      }
      if (["all", "featured"].includes(saved.subTab)) tab = saved.subTab;
    }
  } catch {
    // Storage may be unavailable or contain an obsolete selection.
  }
  const id = new URLSearchParams(location.search).get("addPlayer");
  const activeData = history?.data ?? original;
  let team = activeData.teams[abbr];
  if (id) {
    let foundTeam = team;
    let player = team?.players.find((p) => p.id === id);
    if (!player) {
      for (const t of Object.values(activeData.teams)) {
        const hit = t.players.find((p) => p.id === id);
        if (hit) {
          foundTeam = t;
          player = hit;
          break;
        }
      }
    }
    if (foundTeam && player) {
      const idx = pair[1].team.abbr === foundTeam.abbr ? 1 : 0;
      if (pair[idx].team.abbr !== foundTeam.abbr) {
        if (pair[1 - idx].team.abbr === foundTeam.abbr) {
          pair = [pair[1], pair[0]];
        } else {
          pair[idx] = { team: foundTeam, assets: [] };
        }
      }
      const targetIdx = pair[0].team.abbr === foundTeam.abbr ? 0 : 1;
      if (!pair[targetIdx].assets.includes(player)) pair[targetIdx].assets.push(player);
      tab = "sim";
    } else {
      notice = "此球員不在本季交易名單中，無法自動帶入";
    }
  } else if (team && !new URLSearchParams(location.search).has("offer") && !window.history.state?.tradeRestored) {
    const index = pair[1].team.abbr === abbr ? 1 : 0;
    if (pair[index].team.abbr !== abbr) pair[index] = { team, assets: [] };
    tab = "sim";
  }
  return { pair, history, tab, notice };
}
function Workspace({ original, abbr }: { original: TradeData; abbr: string }) {
  const [restored] = useState(() => restoreTrade(original, abbr));
  const [tab, setTab] = useState(restored.tab),
    [sheet, show] = useState<Sheet>(),
    [index, choose] = useState(0);
  const [history, setHistory] = useState(restored.history);
  const [notice, setNotice] = useState<string | null>(restored.notice);
  const [pair, setPair] = useState<Pair>(restored.pair);
  useLayoutEffect(() => {
    const url = new URL(location.href);
    url.searchParams.delete("addPlayer");
    url.searchParams.delete("offer");
    window.history.replaceState({ ...window.history.state, tradeRestored: true }, "", url);
  }, []);
  function serialize(subTab: string) {
    const s = selection(pair);
    return JSON.stringify({
        teamA: s.teamA, teamB: s.teamB, outA: s.aPlayers, outB: s.bPlayers,
        picksA: s.aPicks, picksB: s.bPicks, subTab, rewound: !!history,
    });
  }
  async function share() {
    const url = new URL(location.href);
    url.searchParams.set("offer", serialize("sim"));
    try {
      await navigator.clipboard.writeText(url.href);
      setNotice("已複製交易連結");
    } catch {
      window.prompt("複製交易連結", url.href);
    }
  }
  useLayoutEffect(() => {
    try {
      sessionStorage.setItem(tradeKey, serialize(tab));
    } catch {
      // Keep the simulator usable when storage is disabled.
    }
  }, [pair, tab, history]);
  const data = history?.data ?? original;
  const logos = useData("trade-logos", () => coreFile("teamsSummary")).data
    ?.teams;
  const result = evalBoth(data, selection(pair));
  const singleSide = !!pair[0].assets.length !== !!pair[1].assets.length;
  const agree = result?.willA.level === "yes" && result.willB.level === "yes";
  const pending = result && (result.evA.rosWarn || result.evB.rosWarn);
  const refused = result?.willA.level === "no" || result?.willB.level === "no";
  const close = () => show(undefined);
  function apply(p: Pair) {
    setPair(p);
    close();
    setTab("sim");
    window.scrollTo(0, 0);
  }
  function change(i: number, s: Side) {
    setPair(i ? [pair[0], s] : [s, pair[1]]);
  }
  function toggle(i: number, x: Asset) {
    const s = pair[i];
    change(i, {
      ...s,
      assets: s.assets.includes(x)
        ? s.assets.filter((a) => a !== x)
        : [...s.assets, x],
    });
  }
  function open(i: number, k: Sheet) {
    choose(i);
    show(k);
  }
  const active = pair[index];
  return (
    <div className="tr-root">
      <Segment
        items={{ sim: "交易模擬", all: "30 隊總覽", featured: "焦點交易" }}
        value={tab}
        onChange={setTab}
      />
      {tab === "all" ? (
        <Overview
          data={original}
          open={(id) => {
            setHistory(undefined);
            apply(initial(original, id));
          }}
        />
      ) : tab === "featured" ? (
        <Featured
          data={original}
          load={(s, p) => {
            setHistory(s);
            apply(p);
          }}
        />
      ) : (
        <>
          {history && (
            <div className="tr-history">
              歷史陣容
              <button
                onClick={() => {
                  apply(initial(unrewind(history), abbr));
                  setHistory(undefined);
                }}
              >
                回到目前陣容
              </button>
            </div>
          )}
          {notice && (
            <div className="tr-history" role="status">
              <span>{notice}</span>
              <button type="button" onClick={() => setNotice(null)}>
                知道了
              </button>
            </div>
          )}
          <div className="tr-grid">
            {pair.map(({ team }, i) => (
              <Card
                key={team.abbr}
                team={team}
                logo={logos?.find((t) => t.abbr === team.abbr)?.id ?? ""}
                will={singleSide ? undefined : i ? result?.willB : result?.willA}
                open={() => open(i, "teams")}
              />
            ))}
            {pair.map((s, i) => (
              <Outgoing
                key={"out" + s.team.abbr}
                side={s}
                remove={(x) => toggle(i, x)}
                add={() => open(i, "assets")}
              />
            ))}
            <div className="tr-center" data-ready={!!result && !singleSide}>
              <div className="tr-verdict">
                <div role="status">
                  {!!pair[0].assets.length !== !!pair[1].assets.length ? (
                    <b>請加入對方資產</b>
                  ) : result ? (
                    <>
                      <b className={!result.ok ? "tr-down" : pending ? "" : "tr-up"}>
                        {!result.ok ? "交易規則未過" : pending ? "名單有條件" : "規則初審通過"}
                      </b>
                      <small>
                        {agree
                          ? "雙方同意"
                          : refused
                            ? "有球隊不同意"
                            : "尚在考慮"}
                      </small>
                    </>
                  ) : (
                    <b>請加入資產</b>
                  )}
                </div>
                <button onClick={() => show("match")}>自動配對</button>
                <button disabled={!result || singleSide} onClick={() => show("details")}>
                  詳情
                </button>
              </div>
              <Impact pair={pair} data={data} result={singleSide ? null : result} />
              {result && <button className="tr-share" onClick={share}>複製交易連結</button>}
            </div>
            <div className="tr-rosters">
              {pair.map((s, i) => (
              <div className="tr-roster" key={"list" + s.team.abbr}>
                <h3>
                  {zh(s.team)} · 補強需求　{needs(s.team)}
                </h3>
                <AssetPicker data={data} incoming={pair[1-i].assets} side={s} toggle={(x) => toggle(i, x)} />
              </div>
              ))}
            </div>
          </div>
          {sheet && (
            <BottomSheet
              title={
                {
                  teams: "選擇球隊",
                  assets: zh(active.team) + " · 加入資產",
                  details: "交易詳情",
                  match: zh(pair[0].team) + " · 自動配對",
                }[sheet]
              }
              onClose={close}
            >
              {sheet === "teams" && (
                <div className="tr-teams">
                  {Object.values(data.teams).map((t) => (
                    <button
                      key={t.abbr}
                      disabled={t === pair[1 - index].team}
                      aria-pressed={t === active.team}
                      onClick={() => {
                        if (t !== active.team)
                          change(index, { team: t, assets: [] });
                        close();
                      }}
                    >
                      {zh(t)}
                      <small>{t.abbr}</small>
                    </button>
                  ))}
                </div>
              )}
              {sheet === "assets" && (
                <AssetPicker
                  data={data} incoming={pair[1-index].assets}
                  side={active}
                  toggle={(x) => toggle(index, x)}
                  close={close}
                />
              )}
              {sheet === "details" && result && (
                <>
                  <p className="tr-note">薪資上限 {fmtM(data.cba.cap)} · 第一土豪線 {fmtM(data.cba.apron1)} · 第二土豪線 {fmtM(data.cba.apron2)}。交易後超過第一線不能增薪，超過第二線另禁合併配薪。</p>
                  <p className="tr-note">雙向合約另計名額，不計配薪。土豪線計薪含獎金，試算保留原隊獎金差額，未計特殊交易例外與已用補員天數。首輪限制只計保證取得的籤。</p>
                  <Details data={data} e={result.evA} w={result.willA} />
                  <Details data={data} e={result.evB} w={result.willB} />
                </>
              )}
              {sheet === "match" && (
                <Match
                  data={data}
                  a={pair[0]}
                  apply={(p) => apply(fromSelection(data, selection(p)))}
                />
              )}
            </BottomSheet>
          )}
        </>
      )}
    </div>
  );
}
export function TradePage() {
  const { data, error, retry } = useData("trade", () => coreFile("trade"));
  const abbr = route().id?.toUpperCase() ?? "";
  if (error) return <EmptyState retry={retry} />;
  if (!data) return <Skeleton />;
  if (Object.keys(data.teams).length < 2)
    return <EmptyState>交易資料不足</EmptyState>;
  return <Workspace key={abbr} original={data} abbr={abbr} />;
}
export default TradePage;
