import { useMemo, useState } from "react";
import {
  BottomSheet,
  EmptyState,
  PlayerAvatar,
  RatingBadge,
  SameOriginBar,
  Segment,
  Skeleton,
} from "../components";
import {
  coreFile,
  playerFile,
  useData,
  type PlayerDetail,
  type PlayerGameLog,
  type Stats,
  type PlayerIndexItem,
} from "../lib/data";
import {
  fmt,
  formatShortGameDate,
  grade,
  pct,
  rank,
  signed,
  translateInjuryStatus,
} from "../lib/format";
import { useFilter, usePreference } from "../lib/navigation";
import { SeasonMetrics } from "../lib/players/Metrics";
import { OvrBreakdown } from "../lib/players/OvrBreakdown";
import "../styles/players.css";

// Source labels are kept intact in the export. Resolve their display names at drill-down.
const componentKeys: Record<string, string> = {
  外線: "outside", 內線: "inside", 持球: "handle", 無球: "offball", 組織: "play",
  外防: "perim", 內防: "rim", 防守意識: "dbon", 三分: "threeValue", 中距離: "mid",
  罰球: "ft", 近框: "short", 製造犯規: "foulDraw", 傳球: "pass", 少失誤: "tovSkill",
  單防: "onBall", 壓迫: "presDisplay", 引力: "gravity", 空檔射手: "spot", 切入順下: "cutroll",
};
const related: Record<string,string[]> = {
  offR: ["advanced"], defR: ["rim","three","hustle"], play: ["pt-Passing"],
  outside: ["pt-CatchShoot","pt-PullUpShot"], threeValue: ["pt-CatchShoot","pt-PullUpShot"],
  inside: ["pt-Drives","syn-Postup"], short: ["pt-Possessions","syn-Postup"],
  drive: ["pt-Drives"], foulDraw: ["pt-Drives"], handle: ["pt-Possessions","pt-Drives"],
  creation: ["syn-Isolation","syn-PRBallHandler","pt-Drives"],
  offball: ["syn-Spotup","syn-Cut","syn-PRRollman"], spot: ["syn-Spotup","syn-OffScreen","syn-Handoff","pt-CatchShoot"],
  cutroll: ["syn-Cut","syn-PRRollman","syn-OffRebound","syn-Transition"],
  pass: ["pt-Passing"], tovSkill: ["pt-Possessions","pt-Drives"],
  perim: ["three","hustle"], onBall: ["three"], presDisplay: ["hustle"],
  rim: ["rim"], help: ["rim"], reb: ["advanced","hustle"], rebound: ["advanced","hustle"],
};
const simple = {
  offR: "進攻",
  defR: "防守",
  play: "組織",
  reb: "籃板",
  outside: "外線",
  inside: "內線",
  handle: "持球",
  offball: "無球",
  perim: "外防",
  rim: "護框",
};
const detail = {
  threeValue: "三分",
  mid: "中距離",
  ft: "罰球",
  short: "近框",
  drive: "切入",
  foulDraw: "製造犯規",
  gravity: "牽制力",
  spot: "定點投射",
  cutroll: "空切順下",
  creation: "持球",
  pass: "傳球",
  tovSkill: "失誤控制",
  rebound: "籃板",
  onBall: "單防",
  presDisplay: "施壓",
  help: "護框",
  dbon: "防守加成",
};
const ranges = { "5": "5場", "10": "10場", all: "全部" };
const labels = {
  min: "MIN",
  pts: "PTS",
  reb: "REB",
  ast: "AST",
  stl: "STL",
  blk: "BLK",
  tov: "TOV",
  pm: "+/-",
};
function bonus(value: number | null | undefined) {
  return value === 0 ? "+0.0" : signed(value);
}
function Abilities({
  p,
  d,
  season,
}: {
  p: PlayerIndexItem;
  d?: PlayerDetail | null;
  season?: string;
}) {
  const data = useData("attrs" + season, () => coreFile("playersAttrs", season));
  const [mode, setMode] = usePreference("mode", "num");
  const [view, setView] = usePreference("view", "lite");
  const [path, setPath] = useState<string[]>([]);
  const key = path.at(-1) ?? "";
  const scale = useMemo(() => {
    const keys = Object.keys({ ...simple, ...detail }).filter(k => k !== "dbon");
    const high = Object.values(data.data?.players ?? {}).reduce(
      (max, row) => Math.max(max, ...keys.map(k => row[k] ?? 0)), 110);
    return Math.ceil(high / 5) * 5;
  }, [data.data]);
  const a = data.data?.players[p.id],
    tip = d?.attrTips?.[key];
  const names: Record<string,string> = { ...simple, ...detail };
  const rows = tip?.rows ?? [];
  const description = key === "dbon" ? "防守對每百回合淨分的加成" :
    tip?.description ?? tip?.d?.toString().replace(/<[^>]*>/g, "");
  const fields: Record<string, string> =
    view === "full" ? { offR: "進攻", defR: "防守", ...detail } : simple;
  if (data.error) return <EmptyState retry={data.retry} />;
  if (!a)
    return data.loading ? <Skeleton /> : <EmptyState>尚無能力評分</EmptyState>;
  return (
    <section>
      <div className="row">
        <h2>能力拆解</h2>
        <Segment
          items={{ num: "分數", grade: "等第" }}
          value={mode}
          onChange={setMode}
        />
      </div>
      <small>刻線為聯盟平均 · 點選查看組成{view === "full" && " · 防守加成以百分位顯示"}</small>
      {Object.entries(fields).map(([k, label]) => {
        const defense = k === "dbon";
        const v = a[k],
          values = Object.values(data.data!.players)
            .map((r) => r[k])
            .filter((x): x is number => x != null);
        return (
          <button className="barrow" key={k} disabled={!d?.attrTips?.[k]} onClick={() => setPath([k])}>
            <span>{label}</span>
            <SameOriginBar
              value={defense && v != null
                ? d?.attrTips?.dbon?.posPct ?? (values.length ? 100 * values.filter(x => x < v).length / values.length : 0)
                : v}
              max={defense ? 100 : scale}
              marker={
                !defense && values.length
                  ? values.reduce((s, x) => s + x, 0) / values.length
                  : undefined
              }
            />
            <b>{defense ? bonus(v) : mode === "grade" ? grade(v) : fmt(v, 0)}</b>
          </button>
        );
      })}
      <button
        className="wide"
        onClick={() => setView(view === "full" ? "lite" : "full")}
      >
        {view === "full" ? "收合詳細能力" : "展開詳細能力"}
      </button>
      {key && tip && (
        <BottomSheet
          title={names[key] + " · " + (key === "dbon" ? bonus(a[key]) : fmt(a[key], 0))}
          key={key}
          onClose={() => setPath([])}
        >
          {path.length > 1 && <button className="ability-back" onClick={() => setPath(path.slice(0, -1))}>
            ‹ 回到{names[path[path.length - 2]]}
          </button>}
          {description && <p>{description}</p>}
          {rows.length > 0 && <small>能力組成 · PR 為評分百分位，# 為名次</small>}
          <dl className="abilityDetails">
            {rows.map(([name, value, pr, place], i) => {
              const child = componentKeys[name];
              return <div key={i}>
                <dt>{child && child !== key && d?.attrTips?.[child] ?
                  <button onClick={() => setPath([...path, child])}>{names[child]} ›</button>
                  : names[child] ?? name}</dt>
                <dd>{value ?? "—"}{pr != null && <small> PR {pr}{place ? " · #" + place : ""}</small>}</dd>
              </div>;
            })}
            {key === "dbon" && <div><dt>每百回合淨分</dt><dd>{bonus(a[key])}</dd></div>}
          </dl>
          {tip.foot?.map(note => <small key={note}>{note.replace(/<[^>]*>/g, "")}</small>)}
          {tip.posPct != null && <p>贏過 {fmt(tip.posPct, 0)}% 同位置球員（場均至少 15 分鐘）</p>}
          {related[key] && <SeasonMetrics key={key} values={d?.seasonStats.advanced} sources={related[key]} />}
        </BottomSheet>
      )}
    </section>
  );
}
function Average({ p, s, title = "本季平均" }: {
  p?: PlayerIndexItem;
  s?: Stats;
  title?: string;
}) {
  return (
    <div className="average">
      <strong>{title}</strong>
      {Object.entries({
        MIN: s?.avg?.min ?? p?.mpg,
        PTS: s?.avg?.pts ?? p?.pts,
        REB: s?.avg?.reb ?? p?.reb,
        AST: s?.avg?.ast ?? p?.ast,
        "TS%": (s?.tsPct as number) ?? p?.tsPct,
      }).map(([k, v]) => (
        <span key={k}>
          <small>{k}</small>
          {k === "TS%" ? pct(v) : fmt(v)}
        </span>
      ))}
    </div>
  );
}
function Logs({ games }: { games: PlayerGameLog[] }) {
  return (
    <div className="logs">
      <div className="log">
        <span>日期　對手</span>
        {"MIN PTS REB AST 評分 FG 3PT FT STL BLK TOV +/-"
          .split(" ")
          .map((k) => (
            <span key={k}>{k}</span>
          ))}
      </div>
      {games.map((g) => (
        <a
          className="log"
          key={g.gameId}
          href={"/games/" + g.date + "/" + g.gameId + "/"}
        >
          <span>
            {formatShortGameDate(g.date, g.tip as string | undefined)} {g.opp}
          </span>
          {[
            fmt(g.min, 0),
            g.pts,
            g.reb,
            g.ast,
            fmt(g.rt),
            g.fg,
            g.tp,
            g.ft,
            g.stl,
            g.blk,
            g.tov,
            g.pm,
          ].map((v, i) => (
            <span key={i}>{v ?? "—"}</span>
          ))}
        </a>
      ))}
      {!games.length && <EmptyState>尚無出賽紀錄</EmptyState>}
    </div>
  );
}
function Trend({
  title,
  points,
}: {
  title: string;
  points: PlayerDetail["ovrHistory"];
}) {
  if (!points.length)
    return (
      <div>
        <h3>{title}</h3>
        <EmptyState />
      </div>
    );
  const vals = points.map((p) => p.o),
    lo = Math.min(...vals),
    hi = Math.max(...vals);
  const x = (i: number) => 6 + (i * 308) / Math.max(1, vals.length - 1),
    y = (i: number) =>
      hi === lo ? 40 : 72 - (64 * (vals[i] - lo)) / (hi - lo);
  return (
    <div>
      <div className="row">
        <h3>{title}</h3>
        <b>{fmt(vals.at(-1))}</b>
      </div>
      <svg className="trend" viewBox="0 0 320 80" aria-label={title}>
        {points.map((p, i) => (
          <g key={i}>
            <title>{p.d + " · " + fmt(p.o)}</title>
            {i > 0 && (
              <line
                x1={x(i - 1)}
                x2={x(i)}
                y1={y(i - 1)}
                y2={y(i)}
                strokeDasharray={p.est || points[i - 1].est ? "4 4" : undefined}
              />
            )}
            <circle cx={x(i)} cy={y(i)} r={vals.length > 25 ? 1 : 2} />
          </g>
        ))}
      </svg>
      <small className="row">
        {points[0].d}
        {points.some((p) => p.est) && <span>虛線為推估</span>}
        <span>{points.at(-1)?.d}</span>
      </small>
    </div>
  );
}
function Numbers({ s, title }: { s?: Stats; title: string }) {
  const [mode, set] = useState("avg");
  const line = s?.[mode] as Stats["avg"];
  return (
    <>
      <div className="row player-unit">
        <h2>{title}</h2>
        <select aria-label="統計單位" value={mode} onChange={e => set(e.target.value)}>
          <option value="avg">場均</option><option value="total">總計</option><option value="per36">每 36 分鐘</option>
        </select>
      </div>
      <div className="numbers">
        {Object.entries(labels).map(([k, label]) => (
          <span key={k}>
            <small>{label}</small>
            {fmt(line?.[k], mode === "total" ? 0 : 1)}
          </span>
        ))}
        {Object.entries({
          fgPct: "FG%",
          fg3Pct: "3P%",
          ftPct: "FT%",
          tsPct: "TS%",
          efgPct: "eFG%",
          astTov: "AST/TOV",
        }).map(([k, label]) => (
          <span key={k}>
            <small>{label}</small>
            {(k === "astTov" ? fmt : pct)(s?.[k] as number)}
          </span>
        ))}
      </div>
    </>
  );
}
export default function PlayerProfilePage({ id }: { id: string }) {
  const [explain, setExplain] = useState(false);
  const season =
    new URLSearchParams(location.search).get("season") || undefined;
  const index = useData("index" + season, () => coreFile("playersIndex", season)),
    currentIndex = useData("index-current", () => coreFile("playersIndex")),
    file = useData(id + season, async (): Promise<PlayerDetail | null> => {
      const result = await playerFile(id, season);
      if (result && season === "2025-26") {
        const row = (await coreFile("statsPlayers", season)).players.find(x => x.id === id);
        return { ...result, attrTips: row?.attrTips ?? {} };
      }
      return result;
    });
  const [tab, setTab] = useFilter(
      "profile." + season + id,
      season === "2025-26" ? "stats" : "recent",
    ),
    [range, setRange] = useFilter(
      "period." + season + id,
      season === "2025-26"
        ? "all"
        : matchMedia("(min-width: 1024px)").matches
          ? "10"
          : "5",
    );
  const p = index.data?.players.find((x) => x.id === id),
    d = file.data;
  if (index.error) return <EmptyState retry={index.retry} />;
  if (!p)
    return index.loading ? <Skeleton /> : <EmptyState>找不到球員</EmptyState>;
  const pool = index.data!.players.filter(x => x.ovr != null);
  const below = pool.filter(x => x.ovr! < (p.ovr ?? -Infinity)).length;
  const games = (d?.games ?? []).slice(0, range === "all" ? undefined : +range);
  const formal = season === "2025-26";
  const stats = formal || range === "all" ? d?.seasonStats :
    range === "5" ? d?.last5Stats : d?.last10Stats;
  const controls = <Segment value={range} onChange={setRange} items={ranges} />;
  return (
    <article className={"profile " + (formal && tab === "recent" ? "stats" : tab)}>
      <div className="identity">
        <PlayerAvatar player={p} />
        <div className="bio">
          <h1>{p.name}</h1>
          <div>
            {p.teamAbbr ? (
              <a href={"/teams/" + p.teamAbbr + "/"}>{p.teamAbbr}</a>
            ) : (
              "—"
            )}{" "}
            {p.pos} {p.ht ? Math.round(p.ht * 2.54) + "cm" : ""}{" "}
            {p.injury?.injury || translateInjuryStatus(p.injury?.status)}
          </div>
        </div>
        <button className="score" disabled={p.ovr == null} onClick={() => setExplain(true)}
          aria-haspopup="dialog" title="查看 OVR 分數與百分位">
          <RatingBadge main value={p.ovr} precise />
          {p.ovr != null && <small className="percentile">贏過 {fmt(100 * below / pool.length, 2)}% ⓘ</small>}
          <small>
            {p.ovrRank != null && <>聯盟 {rank(p.ovrRank)} / {pool.length}</>}
            {p.posRank != null && <span>{p.pos} {rank(p.posRank)} / {pool.filter(x => x.pos === p.pos).length}</span>}
          </small>
        </button>
        <Average p={p} s={d?.seasonStats} />
      </div>
      {explain && <OvrBreakdown pool={pool} season={season ?? "2026-27"} player={p} onClose={() => setExplain(false)} />}
      <div className="summary">
        進攻 {signed(p.off)}
        {d?.offDefRank?.offRank ? ` (${rank(d.offDefRank.offRank)})` : ""} · 防守{" "}
        {signed(p.def)}
        {d?.offDefRank?.defRank ? ` (${rank(d.offDefRank.defRank)})` : ""}
        {!formal && p.dOvr != null ? ` · 近況 ${signed(p.dOvr)}` : ""}
      </div>
      <div className="row mobile">
        <Segment
          value={tab}
          onChange={setTab}
          items={formal ? { skills: "能力", stats: "數據與進階" } : { recent: "近況", skills: "能力", stats: "數據與進階" }}
        />
        {!formal && (tab === "recent" || tab === "stats") && (
          <select aria-label="區間" value={range} onChange={e => setRange(e.target.value)}>
            {Object.entries(ranges).map(([k, v]) => (
              <option key={k} value={k}>{k === "all" ? v : "近 " + v}</option>
            ))}
          </select>
        )}
      </div>
      {formal && <p>2025-26 正式卡僅提供整季數據與能力值</p>}
      {file.error && <EmptyState retry={file.retry} />}
      <div className="columns">
        <div className="primary">
          {!formal && !file.error && <div className="recentPanel">
            <div className="row desktop">
              <h2>近期比賽</h2>
              {controls}
            </div>
            <Average s={stats} title={range === "all" ? "本季場均" : "近 " + range + " 場場均"} />
            {file.loading ? <Skeleton /> : <Logs games={games} />}
          </div>}
          <section className="statsPanel">
            <Numbers s={stats} title={formal || range === "all" ? "本季數據" : "近 " + range + " 場數據"} />
            <SeasonMetrics values={d?.seasonStats.advanced} />
            {!formal && <div className="charts">
              <Trend
                title="OVR 歷史"
                points={[...(d?.ovrHistory ?? [])].sort((a, b) =>
                  a.d.localeCompare(b.d),
                )}
              />
              <Trend
                title="單場評分"
                points={games
                  .filter((g) => g.rt != null)
                  .reverse()
                  .map((g) => ({ d: formatShortGameDate(g.date, g.tip as string | undefined), o: g.rt! }))}
              />
            </div>}
          </section>
        </div>
        <div className="skillsPanel">
          <Abilities p={p} d={d} season={season} />
        </div>
      </div>
      {(() => {
        const curTeam = formal
          ? currentIndex.data?.players.find((x) => x.id === p.id)?.teamAbbr
          : p.teamAbbr;
        return curTeam ? (
          <a className="wide" href={"/trade/" + curTeam + "/?addPlayer=" + p.id}>
            模擬交易這名球員
          </a>
        ) : null;
      })()}
    </article>
  );
}
