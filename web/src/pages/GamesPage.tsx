import { useEffect, useRef, useState } from "react";
import {
  EmptyState,
  RatingBadge,
  SameOriginBar,
  Skeleton,
  TeamLogo,
} from "../components";
import { coreFile, loadGames, loadJSON, useData } from "../lib/data";
import {
  fmt,
  formatShortGameDate,
  formatTaiwanGameDay,
  gameTime,
  getTaiwanGameDate,
  localizeOutEntry,
  pct,
} from "../lib/format";
import { marginOdds } from "../lib/games/predictions";
import { navigate, route, pref, save, usePreference } from "../lib/navigation";
import "../styles/games.css";

const sides = ["away", "home"] as const;
type Side = (typeof sides)[number];
type Pair<T> = Record<Side, T>;
type Match = Pair<string> & {
  id: string;
  status: "scheduled" | "live" | "final";
  tip?: string;
  score?: Pair<number>;
  winner?: string;
  rec?: Pair<string>;
  live?: { txt: string; p: number; clk: string };
  leaders?: Partial<Pair<{ id: string; name: string; pts: number }>>;
  pred?: {
    a: number;
    h: number;
    ph: number;
    m: number;
    st: string;
    out?: { a: string[]; h: string[] };
  } | null;
};
export type Schedule = {
  teams: Record<string, { id: string; name: string; nick: string }>;
  dates: string[];
  latest: string;
  games: Record<string, Match[]>;
  generatedAt: string;
};
type Data = Schedule & { boxes: Record<string, string>; names: Record<string, string> };
async function schedule(key: "gamesToday" | "gamesAll") {
  const { files } = await loadGames();
  return { ...await loadJSON<Schedule>(files[key]), boxes: files.boxes };
}
function teamName(data: Data, abbr: string) {
  return data.names[abbr] ?? abbr;
}
type Props = { g: Match; date: string; data: Data; eastern: boolean };
function shift(day: string, n: number) {
  return new Date(Date.parse(day) + 86400000 * n).toISOString().slice(0, 10);
}
function firstTip(data: Data, date: string) {
  return data.games[date]?.flatMap(({ tip }) =>
    tip && Number.isFinite(Date.parse(tip)) ? [tip] : [],
  ).sort((a,b) => Date.parse(a) - Date.parse(b))[0];
}
function localDay(data: Data, date: string, eastern = false) {
  return formatTaiwanGameDay(date, firstTip(data, date), eastern);
}
function Score({
  g,
  date,
  data,
  eastern,
  detail = false,
  selected = false,
}: Props & { detail?: boolean; selected?: boolean }) {
  const scheduled = g.status === "scheduled",
    p = scheduled ? g.pred : null;
  const live = g.live;
  const home = p ? Math.round(p.ph * 100) : 0;
  return (
    <article className="gm-card" data-selected={selected}>
      {!detail && (
        <a
          className="gm-open"
          aria-label={teamName(data, g.away) + " 對 " + teamName(data, g.home) + " 單場詳情"}
          href={"/games/" + date + "/" + g.id + "/"}
          onClick={(e) => {
            if (
              e.button === 0 &&
              !e.ctrlKey &&
              !e.metaKey &&
              !e.shiftKey &&
              !e.altKey
            ) {
              e.preventDefault();
              const y = matchMedia("(min-width: 1024px)").matches ? scrollY : 0;
              navigate(e.currentTarget.href);
              history.replaceState(
                { ...history.state, fromGames: true, y },
                "",
              );
            }
          }}
        />
      )}
      <div className="gm-meta">
        <span>
          {scheduled ? (
            g.tip ? (
              gameTime(g.tip, eastern) + (eastern ? " 美東" : " 台灣")
            ) : (
              "時間待定"
            )
          ) : g.status === "live" ? (
            <b className="gm-live">
              進行中 ·{" "}
              {live?.txt?.replace(/^Half(?:time)?$/i, "中場") || [live?.p && "Q" + live.p, live?.clk].join(" ")}
            </b>
          ) : (
            "完賽"
          )}
        </span>
        <span>
          {scheduled
            ? p
              ? "賽前預測 · " + (p.st === "T-0" ? "賽前名單" : p.st === "T-1" ? "早盤" : "預估名單")
              : "尚無預測"
            : g.status === "live"
              ? gameTime(data.generatedAt, eastern) + " 更新"
              : "最終比分"}
        </span>
      </div>
      {sides.map((side) => {
        const abbr = g[side],
          team = data.teams[abbr],
          win = g.winner === abbr,
          leader = g.leaders?.[side],
          odds = side === "home" ? home : 100 - home;
        return (
          <div className="gm-side" key={side} data-win={g.winner ? win : undefined}>
            <a href={"/teams/" + abbr + "/"}>
              <TeamLogo id={team?.id} abbr={abbr} size={32} />
              <span>
                {teamName(data, abbr)}
                <small>
                  {side === "home" ? "主" : "客"} · {g.rec?.[side] || teamName(data, abbr)}
                </small>
              </span>
            </a>
            {leader ? (
              <a className="gm-leader" href={"/players/" + leader.id + "/"}>
                <span>
                  {leader.name}
                  <small>{leader.pts} 分</small>
                </span>
              </a>
            ) : p ? (
              <span className="gm-odds">
                {odds}%<SameOriginBar value={odds} />
              </span>
            ) : (
              <span />
            )}
            <span className="gm-score">
              {win && "✓ "}
              {scheduled
                ? (p?.[side === "home" ? "h" : "a"] ?? "—")
                : (g.score?.[side] ?? "—")}
            </span>
          </div>
        );
      })}
    </article>
  );
}
const columns = {
  min: "MIN",
  pts: "PTS",
  reb: "REB",
  ast: "AST",
  rt: "評分",
  fg: "FG",
  tp: "3PT",
  ft: "FT",
  stl: "STL",
  blk: "BLK",
  tov: "TO",
  oreb: "OREB",
  dreb: "DREB",
  pf: "PF",
  pm: "+/−",
};
type Stat = keyof typeof columns;
type Line = Partial<Record<Stat, number | string>>;
type Player = Line & { pid: string; n: string; fb?: boolean; st?: number };
type Box = Pair<Player[]> & { team: Pair<Line> };
const keys = Object.keys(columns) as Stat[];
function cells(row: Line & { fb?: boolean }) {
  return keys.map((k) => {
    const v = row[k];
    return (
      <td key={k}>
        {v == null
          ? "—"
          : k === "rt"
            ? fmt(Math.max(0, +v)) + (row.fb ? "*" : "")
            : k === "pm" && +v > 0
              ? "+" + v
              : v}
      </td>
    );
  });
}
function BoxScore({ g, date, data }: Props) {
  const [side, setSide] = useState<Side>("away");
  const path = data.boxes[date.slice(0, 7)];
  const reqId = useRef(0);
  const result = useData(path + ":" + g.id, async () => {
    const id = ++reqId.current;
    if (!path) return null;
    const boxes = await loadJSON<{ games: Record<string, Box> }>(path);
    return id === reqId.current ? boxes.games[g.id] ?? null : null;
  });
  if (result.loading) return <Skeleton />;
  if (result.error) return <EmptyState retry={result.retry} />;
  const box = result.data;
  if (!box) return <EmptyState>本場數據尚未公布</EmptyState>;
  const total = box.team[side],
    rows = box[side];
  return (
    <div className="gm-panel">
      <div className="gm-meta">
        <h2>單場數據</h2>
        <span>左右滑動看完整欄位</span>
      </div>
      <div className="gm-tabs">
        {sides.map((s) => (
          <button key={s} aria-pressed={side === s} onClick={() => setSide(s)}>
            {s === "away" ? "客隊" : "主隊"} · {teamName(data, g[s])}
          </button>
        ))}
      </div>
      <div className="gm-scroll" key={side}>
        <table aria-label={teamName(data, g[side]) + " Box Score"}>
          <thead>
            <tr>
              <th>球員</th>
              {keys.map((k) => (
                <th key={k}>{columns[k]}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.pid}>
                <th scope="row">
                  <a title={row.n} href={"/players/" + row.pid + "/"}>
                    <span>{row.n}</span>
                  </a>
                </th>
                {cells(row)}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th>球隊合計</th>
              {cells(total)}
            </tr>
          </tfoot>
        </table>
      </div>
      <div className="gm-shoot">
        {(["fg", "tp", "ft"] as const).map((k) => {
          const [made, attempts] = String(total[k]).split("-").map(Number);
          return (
            <span key={k}>
              {columns[k]} <b>{attempts ? pct(made / attempts) : "—"}</b>
            </span>
          );
        })}
      </div>
      {rows.some((r) => r.fb) && (
        <small>* 缺少防守對位資料，評分僅依 Box Score 計算。</small>
      )}
    </div>
  );
}
function MarginOdds({ g, data }: Props) {
  const odds = g.pred && marginOdds(g.pred.m);
  return (
    <>
      {odds && (
        <div className="gm-panel">
          <div className="gm-meta">
            <h2>預測勝分差</h2>
            <span>主讓 4.5 · {pct(odds.homeCover)}</span>
          </div>
          <div className="gm-bins">
            <span>獲勝方</span>
            <span>1–4 分</span>
            <span>5–9 分</span>
            <span>10+ 分</span>
          </div>
          {sides.map((s) => (
            <div key={s} className="gm-bins">
              <b>{teamName(data, g[s])}</b>
              {odds[s].map((n, i) => (
                <span key={i}>
                  {pct(n)}
                  <SameOriginBar value={n} max={1} />
                </span>
              ))}
            </div>
          ))}
        </div>
      )}
    </>
  );
}
function PregameRecap(props: Props) {
  const { g, data } = props;
  const p = g.pred;
  return (
    <details className="gm-pregame-recap">
      <summary>賽前預測與可用陣容</summary>
      {p ? (
        <>
          <div className="gm-panel">
            <h2>賽前預測</h2>
            <div className="gm-bins">
              <span>球隊</span><span>預測比分</span><span>最終比分</span><span>預測勝率</span>
            </div>
            {sides.map((side) => {
              const home = side === "home";
              const prob = home ? p.ph : 1 - p.ph;
              return (
                <div className="gm-bins" key={side}>
                  <b>{teamName(data, g[side])}（{home ? "主" : "客"}）</b>
                  <span>{home ? p.h : p.a}</span>
                  <strong>{g.score?.[side] ?? "—"}</strong>
                  <span>{pct(prob)}<SameOriginBar value={prob} max={1} /></span>
                </div>
              );
            })}
          </div>
          <MarginOdds {...props} />
          <div className="gm-panel">
            <h2>賽前缺陣名單</h2>
            <small>當時完整輪換未封存</small>
            {sides.map((side) => (
              <p key={side}>
                {teamName(data, g[side])} ·{" "}
                {p.out?.[side === "away" ? "a" : "h"]
                  ?.map(localizeOutEntry)
                  .join("、") || "無缺陣紀錄"}
              </p>
            ))}
          </div>
        </>
      ) : <p>本場尚無賽前預測紀錄</p>}
    </details>
  );
}
function Preview(props: Props) {
  const { g, data } = props;
  const teams = useData("rotation", () => coreFile("teamsDetail"));
  return (
    <>
      <MarginOdds {...props} />
      <div className="gm-panel">
        <h2>今日可用輪換</h2>
        {teams.loading ? (
          <Skeleton />
        ) : teams.error ? (
          <EmptyState retry={teams.retry} />
        ) : (
          <div className="gm-pair">
            {sides.map((s) => {
              const t = teams.data?.teams[g[s]],
                excluded =
                  g.pred?.out?.[s === "away" ? "a" : "h"] ??
                  t?.injured.map((p) => p.name + " (" + p.status + ")") ??
                  [];
              const out = new Set(
                excluded.map((n) => n.replace(/\s*\([^()]*\)$/, "").trim()),
              );
              const rotation =
                t?.rotationToday.filter((p) => !out.has(p.name)) ?? [];
              return (
                <div key={s}>
                  <h3>
                    {teamName(data, g[s])} · {s === "away" ? "客" : "主"}
                  </h3>
                  <small>球員 / OVR</small>
                  {rotation.length ? (
                    rotation.map((p) => (
                      <a key={p.pid} href={"/players/" + p.pid + "/"}>
                        <span>{p.name}</span>
                        <RatingBadge value={p.ovr} />
                      </a>
                    ))
                  ) : (
                    <p>尚無輪換資料</p>
                  )}
                  <h3>{g.pred?.out ? "預測排除名單" : "傷兵名單"}</h3>
                  {excluded.map((n) => (
                    <small key={n}>{localizeOutEntry(n)}</small>
                  ))}
                  {!excluded.length && <small>—</small>}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </>
  );
}
function Calendar({
  data,
  date,
  today,
  eastern,
  setZone,
  team,
  filter,
  dates,
}: {
  data: Data;
  date: string;
  today: string;
  eastern: boolean;
  setZone: (v: string) => void;
  team: string;
  filter: (v: string) => void;
  dates: string[];
}) {
  const [start, setStart] = useState<number>();
  const prev = dates.filter((d) => d < date).at(-1),
    next = dates.find((d) => d > date);
  function go(d: string) {
    navigate("/games/" + d + "/");
  }
  return (
    <div className="gm-calendar">
      <div className="gm-controls">
        <button onClick={() => go(today)}>今天</button>
        <select
          aria-label="篩選球隊"
          value={team}
          onChange={(e) => filter(e.target.value)}
        >
          <option value="">全部球隊</option>
          {Object.keys(data.teams).map((abbr) => (
            <option key={abbr} value={abbr}>
              {teamName(data, abbr)}
            </option>
          ))}
        </select>
        <button
          onClick={() => setZone(eastern ? "TW" : "ET")}
          aria-label="切換開賽時區"
        >
          {eastern ? "美東時間" : "台灣時間"} ⇄
        </button>
      </div>
      {team && (
        <div className="gm-tabs">
          <button disabled={!prev} onClick={() => prev && go(prev)}>
            ‹ 上一場
          </button>
          <button disabled={!next} onClick={() => next && go(next)}>
            下一場 ›
          </button>
        </div>
      )}
      <div className="gm-meta">
        <button aria-label="上一週" onClick={() => go(shift(date, -7))}>
          ‹
        </button>
        <span>{localDay(data, date, eastern)} · {eastern ? "美東" : "台灣"}日期</span>
        <button aria-label="下一週" onClick={() => go(shift(date, 7))}>
          ›
        </button>
      </div>
      <div
        className="gm-days"
        onTouchStart={(e) => setStart(e.touches[0].clientX)}
        onTouchEnd={(e) => {
          const dx = e.changedTouches[0].clientX - (start ?? 0);
          if (
            start != null &&
            Math.abs(dx) > 60 &&
            e.currentTarget.scrollWidth === e.currentTarget.clientWidth
          )
            go(shift(date, dx < 0 ? 7 : -7));
        }}
      >
        {Array.from({ length: 7 }, (_, i) => {
          const d = shift(date, i - 3),
            tw = localDay(data, d, eastern);
          return (
            <button key={d} aria-pressed={date === d} onClick={() => go(d)}>
              <small>週{"日一二三四五六"[new Date(tw).getUTCDay()]}</small>
              {formatShortGameDate(d, firstTip(data, d), eastern)}
            </button>
          );
        })}
      </div>
    </div>
  );
}
export function GamesPage() {
  const current = useData("gamesToday", () => schedule("gamesToday"));
  const all = useData("gamesAll", () => schedule("gamesAll"));
  const summary = useData("game-teams", () => coreFile("teamsSummary"));
  const { id, gameId } = route();
  const [filter, setFilter] = useState(() => pref("games-team"));
  const [zone, setZone] = usePreference("games-zone", "TW");
  const [wide, setWide] = useState(
    () => matchMedia("(min-width: 1024px)").matches,
  );
  useEffect(() => {
    const media = matchMedia("(min-width: 1024px)");
    const update = () => setWide(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  const base = current.data ?? all.data;
  if (!base) return current.error && all.error ? <EmptyState retry={() => { current.retry(); all.retry(); }} /> : <Skeleton />;
  if (id && !base.games[id] && !all.data)
    return all.error ? <EmptyState retry={all.retry} /> : <Skeleton />;
  const data: Data = {
    ...base,
    teams: { ...all.data?.teams, ...base.teams },
    games: { ...all.data?.games, ...base.games },
    dates: [...new Set([...(all.data?.dates ?? []), ...base.dates])].sort(),
    names: Object.fromEntries((summary.data?.teams ?? []).map((t) => [
      t.abbr, t.aliases?.filter((n) => /[一-鿿]/.test(n)).sort((a,b) => a.length - b.length)[0] ?? t.abbr,
    ])),
  };
  const today = getTaiwanGameDate(data);
  const date =
    id && /^\d{4}-\d\d-\d\d$/.test(id) && Number.isFinite(Date.parse(id))
      ? id
      : today;
  const match = data.games[date]?.find((g) => g.id === gameId);
  const team =
    match && match.home !== filter && match.away !== filter ? "" : filter;
  const games = (d: string) =>
    (data.games[d] ?? []).filter(
      (g) => !team || g.home === team || g.away === team,
    );
  const dates = data.dates.filter((d) => games(d).length);
  const idle = date === today && localDay(data, date) !== getTaiwanGameDate();
  const empty = (!games(date).length || idle) && !match;
  const previous = dates
    .filter((d) => d <= date && games(d).some((g) => g.status === "final"))
    .at(-1);
  const next = dates.find(
    (d) => d >= date && games(d).some((g) => g.status !== "final"),
  );
  const groups = empty
    ? [...new Set([previous, next].filter((d): d is string => !!d))]
    : [date];
  const selectedDate = match ? date : groups[0];
  const selected = match || (selectedDate && games(selectedDate)[0]);
  const eastern = zone === "ET";
  const detail = selected && { g: selected, date: selectedDate, data, eastern };
  return (
    <section className="gm-layout">
      {(wide || !gameId) && (
        <div className="gm-list">
          <Calendar
            {...{ data, date, today, eastern, setZone, team, dates }}
            filter={(v) => {
              save("games-team", v);
              setFilter(v);
              if (gameId) navigate("/games/" + date + "/");
            }}
          />
          {empty && (
            <small>
              {teamName(data, team)} {idle ? "今天" : "當日"}無賽事
            </small>
          )}
          {groups.map((d) => (
            <div className="gm-group" key={d}>
              {empty && (
                <h3>
                  {localDay(data, d, eastern)} ·{" "}
                  {d === previous ? "最近賽果" : "接下來的賽事"}
                </h3>
              )}
              {games(d).map((g) => (
                <Score
                  key={g.id}
                  {...{ g, date: d, data, eastern }}
                  selected={wide && !!selected && selected.id === g.id}
                />
              ))}
            </div>
          ))}
          {all.error && <EmptyState retry={all.retry}>完整賽程載入失敗</EmptyState>}
          {!groups.length && !all.error && (all.loading ? <Skeleton /> : <EmptyState>本季尚無賽程</EmptyState>)}
        </div>
      )}
      {(wide || gameId) && (
        <div className="gm-detail">
          {gameId && !wide && (
            <button
              onClick={() =>
                history.state?.fromGames
                  ? history.back()
                  : navigate("/games/" + date + "/")
              }
            >
              ‹ 返回賽程
            </button>
          )}
          {gameId && !match ? (
            <EmptyState>查無這場比賽</EmptyState>
          ) : (
            detail && (
              <>
                <Score {...detail} detail />
                {detail.g.status === "scheduled" ? (
                  <Preview {...detail} />
                ) : (
                  <>
                    <BoxScore key={detail.g.id} {...detail} />
                    {detail.g.status === "final" && <PregameRecap key={"recap-" + detail.g.id} {...detail} />}
                  </>
                )}
              </>
            )
          )}
        </div>
      )}
    </section>
  );
}
export default GamesPage;
