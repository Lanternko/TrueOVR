import { useLayoutEffect, useRef, useState } from "react";
import { EmptyState, PlayerAvatar, ratingColor, Segment, Skeleton } from "../components";
import { OvrBreakdown } from "../lib/players/OvrBreakdown";
import { coreFile, useData, type Stats, type StatLine } from "../lib/data";
import { fmt, grade, pct, signed, type Numeric } from "../lib/format";
import { usePreference } from "../lib/navigation";
import "../styles/lists.css";
import "../styles/players.css";
import { groups, lowerIsBetter, metric, minimumSample } from "../lib/players/Metrics";

const compact = {
  ovr: "OVR",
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
const detailed = {
  ovr: "OVR",
  offR: "進攻",
  defR: "防守",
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
  mpg: "分鐘",
  form: "近況",
};
const quick = {
  pts: "PTS",
  reb: "REB",
  ast: "AST",
  stl: "STL",
  blk: "BLK",
  fg3m: "3PM",
  fgPct: "FG%",
  tsPct: "TS%",
  efgPct: "eFG%",
  pm: "+/-",
  rt: "評分",
};
const metrics = {
  ...quick,
  gp: "GP",
  min: "MIN",
  tov: "TOV",
  fgm: "FGM",
  fga: "FGA",
  fg3a: "3PA",
  fg3Pct: "3P%",
  ftm: "FTM",
  fta: "FTA",
  ftPct: "FT%",
  oreb: "OREB",
  dreb: "DREB",
  pf: "PF",
  astTov: "AST/TO",
};
const initial = {
  q: "",
  team: "",
  pos: "",
  rookie: false,
  minimum: true,
  range: "s",
  unit: "avg",
  detail: matchMedia("(min-width: 1024px)").matches,
  ratings: { key: "ovr", asc: false },
  stats: { key: "pts", asc: false },
  page: 0,
};
type Filters = typeof initial;
const normalize = (s: string) =>
  s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
function valuesFor(line: Stats | undefined, unit: string): StatLine {
  const values: StatLine = {};
  const totals = line?.[unit];
  for (const k of Object.keys(metrics)) {
    const v = line?.[k] ?? (typeof totals === "object" ? totals?.[k] : null);
    values[k] = typeof v === "number" ? v : null;
  }
  return values;
}
const pageSize = 50;
export function PlayersPage() {
  const [query, setQuery] = useState(
    () => new URLSearchParams(location.search),
  );
  const season = query.get("season") === "2025-26" ? "2025-26" : "2026-27";
  const view = query.get("view") === "stats" ? "stats" : "ratings";
  const stats = view === "stats";
  const [f, setFilters] = useState<Filters>(
    () => {
      if (history.state?.lsFilters) return history.state.lsFilters;
      const sort = query.get("sort");
      return stats && sort && Object.hasOwn(metrics, sort)
        ? { ...initial, stats: {key: sort, asc: lowerIsBetter(sort)} } : initial;
    },
  );
  const availableGroups = groups.filter(g => season !== "2025-26" ||
    !["advanced", "rim", "three"].includes(g.source));
  const group = stats ? availableGroups.find(g => g.source === query.get("group")) : undefined;
  const [mode, setMode] = usePreference("mode", "num");
  const scroller = useRef<HTMLDivElement>(null);
  const headings = useRef<HTMLDivElement>(null);
  const [explain, setExplain] = useState(false);
  const { data, error, retry } = useData("ls-" + season + view, async () => {
    const [index, attrs, lines] = await Promise.all([
      coreFile("playersIndex", season),
      stats ? null : coreFile("playersAttrs", season),
      stats ? coreFile("statsPlayers", season) : null,
    ]);
    return {
      players: index.players,
      attrs: attrs?.players,
      lines: new Map(lines?.players.map((p) => [p.id, p])),
    };
  });
  useLayoutEffect(() => {
    if (data && scroller.current && headings.current)
      headings.current.scrollLeft = scroller.current.scrollLeft = history.state?.lsX ?? 0;
  }, [data]);
  function update(patch: Partial<Filters>, params?: Record<string, string>) {
    const next = { ...f, page: 0, ...patch };
    const url = new URL(location.href);
    if (params) {
      Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
      setQuery(url.searchParams);
    }
    history.replaceState(
      {
        ...history.state,
        lsFilters: next,
        lsX: params ? 0 : scroller.current?.scrollLeft,
      },
      "",
      url,
    );
    setFilters(next);
    if ((params || patch.detail != null) && scroller.current) scroller.current.scrollLeft = 0;
    if (patch.page != null) window.scrollTo(0, 0);
  }
  const columns: Record<string, string> = stats
    ? group?.columns ?? metrics
    : f.detail
      ? detailed
      : compact;
  const { key, asc } = Object.hasOwn(columns, f[view].key)
    ? f[view] : { key: Object.keys(columns)[0], asc: lowerIsBetter(Object.keys(columns)[0]) };
  const sample = group && f.minimum ? minimumSample(key) : undefined;
  function sort(k: string) {
    // A newly selected rate moves next to its sample size. Keep both in view.
    if (k !== key && group && f.minimum && minimumSample(k) && scroller.current) {
      scroller.current.scrollLeft = 0;
    }
    update({ [view]: { key: k, asc: k === key ? !asc : lowerIsBetter(k) } });
  }
  const teams = [
    ...new Set(data?.players.map((p) => p.teamAbbr).filter(Boolean)),
  ].sort();
  const search = normalize(f.q.trim());
  const rows = (data?.players ?? [])
    .flatMap((p) => {
      const line = data?.lines.get(p.id);
      if (stats && (!line || Number(line.s?.gp ?? 0) < (f.minimum ? 10 : 1)))
        return [];
      if (
        (f.team && p.teamAbbr !== f.team) ||
        (f.pos && !p.pos?.endsWith(f.pos)) ||
        (f.rookie && !p.rookie)
      )
        return [];
      if (
        search &&
        !normalize(
          [p.name, p.shortName, p.teamAbbr, ...(p.aliases ?? [])].join(" "),
        ).includes(search)
      )
        return [];
      const values: StatLine = stats
        ? group ? line?.s.advanced ?? {} : valuesFor(line?.[f.range as "s" | "l5" | "l10"], f.unit)
        : { ...data?.attrs?.[p.id], ovr: p.ovr };
      if (group && !Object.keys(columns).some(k => values[k] != null)) return [];
      if (sample && (values[sample.key] ?? 0) < sample.min) return [];
      return [{ p, values, value: values[key] }];
    })
    .sort(({ value: a }, { value: b }) =>
      a == null || b == null
        ? Number(a == null) - Number(b == null)
        : asc
          ? a - b
          : b - a,
    );
  let rank = 0;
  const ranked = rows.map((row, i) => {
    if (!i || row.value !== rows[i - 1].value) rank = i + 1;
    return { ...row, rank: row.value == null ? "—" : rank };
  });
  const pages = Math.ceil(rows.length / pageSize);
  const rated = data?.players.filter(p => p.ovr != null) ?? [];
  const showLeagueRank = key === "ovr" && !asc;
  const filtered = Boolean(search || f.team || f.pos || f.rookie);
  const page = Math.max(0, Math.min(f.page, pages - 1));
  function show(k: string, v: Numeric, pinned = false) {
    if (group) return metric(k, v);
    if (stats) {
      if (k.endsWith("Pct")) return pct(v);
      const integer =
        k === "gp" || (f.unit === "total" && !["rt", "astTov"].includes(k));
      return (
        (k === "pm" && v != null && v > 0 ? "+" : "") + fmt(v, integer ? 0 : 1)
      );
    }
    if (k === "mpg") return fmt(v);
    if (k === "form" || k === "dbon") return signed(v);
    return (
      <span style={{ color: pinned && k === "ovr" ? ratingColor(v) : undefined }}>
        {mode === "grade" ? grade(v) : fmt(v, k === "ovr" ? 1 : 0)}
      </span>
    );
  }
  const keys = Object.keys(columns).filter((k) => k !== key);
  if (sample && keys.includes(sample.key)) {
    keys.splice(keys.indexOf(sample.key), 1);
    keys.unshift(sample.key);
  }
  function heading(k: string, pinned = false) {
    return (
      <button
        key={pinned ? "current" : k}
        className={pinned ? "ls-current" : undefined}
        aria-pressed={key === k}
        onClick={() => sort(k)}
      >
        {columns[k]}
        {pinned && (asc ? "↑" : "↓")}
      </button>
    );
  }
  return (
    <div className="ls-page player-list">
      <div className="ls-top ls-switch">
        <h1 className="desktop">球員排行</h1>
        <Segment
          items={{ ratings: "能力", stats: "數據" }}
          value={view}
          onChange={(view) => update({}, { view })}
        />
        <select
          aria-label="賽季"
          value={season}
          onChange={(e) => update({ team: "", stats: initial.stats }, { season: e.target.value, group: "" })}
        >
          <option>2026-27</option>
          <option>2025-26</option>
        </select>
      </div>
      <div className="ls-controls">
        <input
          aria-label="搜尋球員"
          type="search"
          placeholder="搜尋球員"
          value={f.q}
          onChange={(e) => update({ q: e.target.value })}
        />
        <select
          aria-label="位置"
          value={f.pos}
          onChange={(e) => update({ pos: e.target.value })}
        >
          <option value="">全部位置</option>
          <option>G</option>
          <option>F</option>
          <option>C</option>
        </select>
        <select
          aria-label="球隊"
          value={f.team}
          onChange={(e) => update({ team: e.target.value })}
        >
          <option value="">全部球隊</option>
          {teams.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <button
          aria-pressed={f.rookie}
          onClick={() => update({ rookie: !f.rookie })}
        >
          新秀
        </button>
        {stats ? (
          <>
            <select aria-label="數據分組" value={group?.source ?? ""} onChange={e => {
              const next = groups.find(g => g.source === e.target.value);
              update({ stats: next ? { key: Object.keys(next.columns)[0], asc: lowerIsBetter(Object.keys(next.columns)[0]) } : initial.stats },
                { group: e.target.value });
              if (scroller.current) scroller.current.scrollLeft = 0;
            }}>
              <option value="">基本數據</option>
              {["進階與追蹤","進攻打法"].map((label,i) => <optgroup key={label} label={label}>
                {availableGroups.filter(g => g.source.startsWith("syn-") === Boolean(i)).map(g =>
                  <option key={g.source} value={g.source}>{g.title}</option>)}
              </optgroup>)}
            </select>
            {!group && <><select
              aria-label="區間"
              value={f.range}
              onChange={(e) => update({ range: e.target.value })}
            >
              <option value="s">本季</option>
              <option value="l10">近10場</option>
              <option value="l5">近5場</option>
            </select>
            <select
              aria-label="口徑"
              value={f.unit}
              onChange={(e) => update({ unit: e.target.value })}
            >
              <option value="avg">場均</option>
              <option value="total">總計</option>
              <option value="per36">每36</option>
            </select></>}
            <Segment
              items={{ min: "≥10場", all: "全部" }}
              value={f.minimum ? "min" : "all"}
              onChange={(v) => update({ minimum: v === "min" })}
            />
          </>
        ) : (
          <>
            <Segment
              items={{ lite: "精簡", full: "詳細" }}
              value={f.detail ? "full" : "lite"}
              onChange={(v) => {
                const detail = v === "full";
                update({
                  detail,
                  ratings:
                    key in (detail ? detailed : compact)
                      ? f.ratings
                      : initial.ratings,
                });
              }}
            />
            <Segment
              items={{ num: "分數", grade: "等第" }}
              value={mode}
              onChange={setMode}
            />
          </>
        )}
      </div>
      {group && <p className="metric-note">
        {sample && <strong>{sample.label} ≥ {sample.min} · </strong>}
        {lowerIsBetter(key) && <strong>{columns[key]}越低越好 · </strong>}
        整季累計 · {group.note}
      </p>}
      {stats && !group && (
        <div className="ls-chips">
          {Object.keys(quick).map((k) => heading(k))}
        </div>
      )}
      {error ? (
        <EmptyState retry={retry} />
      ) : !data ? (
        <Skeleton />
      ) : !rows.length ? (
        <EmptyState>沒有符合條件的球員</EmptyState>
      ) : (
        <>
          <div className="ls-scroll ls-sticky-head" ref={headings}
            onScroll={e => { if (scroller.current) scroller.current.scrollLeft = e.currentTarget.scrollLeft; }}>
            <div className="ls-player ls-head">
              <span>#</span>
              {showLeagueRank ? (
                <button className="ls-rating-help" aria-label="查看 OVR 評分與聯盟排名說明" onClick={() => setExplain(true)}>
                  {filtered ? "聯盟名次" : "聯盟 " + rated.length + " 人"}
                  <span aria-hidden="true">i</span>
                </button>
              ) : <span>{filtered ? "篩選 " : "球員 "}{rows.length} 人</span>}
              {heading(key, true)}
              {keys.map((k) => heading(k))}
            </div>
          </div>
          <div className="ls-scroll" ref={scroller}
            onScroll={e => { if (headings.current) headings.current.scrollLeft = e.currentTarget.scrollLeft; }}>
            {ranked
              .slice(page * pageSize, (page + 1) * pageSize)
              .map(({ p, values, value, rank }) => (
                <a
                  key={p.id}
                  className="ls-player ls-link"
                  href={"/players/" + p.id + "/?season=" + season}
                  onClick={() =>
                    history.replaceState(
                      {
                        ...history.state,
                        lsX: scroller.current?.scrollLeft,
                        lsFilters: f,
                      },
                      "",
                    )
                  }
                >
                  <span>{showLeagueRank ? p.ovrRank ?? "—" : rank}</span>
                  <span title={p.name}>
                    <PlayerAvatar player={p} size={32} />
                    <strong className={(p.shortName || p.name).length > 15 ? "long-name" : undefined}>
                      <span className="ls-wide">{p.name}</span>
                      <span className="ls-small">{p.shortName || p.name}</span>
                    </strong>
                    <small>
                      {p.teamAbbr || "—"} · {p.pos || "—"}
                    </small>
                  </span>
                  <strong className="ls-current">
                    {show(key, value, true)}
                  </strong>
                  {keys.map((k) => (
                    <span key={k}>{show(k, values[k])}</span>
                  ))}
                </a>
              ))}
          </div>
          {explain && (
            <OvrBreakdown pool={rated} season={season} onClose={() => setExplain(false)} />
          )}
          <div className="ls-pager">
            <button disabled={!page} onClick={() => update({ page: page - 1 })}>
              上一頁
            </button>
            {page + 1} / {pages}
            <button
              disabled={page + 1 >= pages}
              onClick={() => update({ page: page + 1 })}
            >
              下一頁
            </button>
          </div>
        </>
      )}
    </div>
  );
}
export default PlayersPage;
