import { useState } from "react";
import {
  BottomSheet,
  EmptyState,
  PlayerAvatar,
  RatingBadge,
  SameOriginBar,
  Segment,
  Skeleton,
  TeamLogo,
} from "../components";
import {
  coreFile,
  useData,
  type Game,
  type TeamDetail,
  type TeamSummaryItem,
} from "../lib/data";
import { fmt, rank, signed, gameTime, formatShortGameDate } from "../lib/format";
import { useFilter } from "../lib/navigation";
import { outlookLabels, useTeamOutlook } from "../lib/teamOutlook";
import "../styles/team.css";
const dimensions: Record<string, string> = {
  outside: "外線",
  inside: "內線",
  handle: "持球",
  play: "組織",
  perim: "外防",
  rim: "護框",
  reb: "籃板",
};
function Strengths({ team: t }: { team: TeamSummaryItem }) {
  const [full, set] = useState(false);
  const keys = Object.keys(dimensions).sort(
    (a, b) => (t.attrRanks[a] ?? 31) - (t.attrRanks[b] ?? 31),
  );
  return (
    <section>
      <h2>{full ? "七項能力" : "優勢與弱項"}</h2>
      {(full ? keys : [...keys.slice(0, 2), ...keys.slice(-2)]).map((k) => {
        const r = t.attrRanks[k],
          v = t.attrs[k],
          avg = t.attrLeagueAvg[k];
        return (
          <div key={k} className="barrow">
            <span>{dimensions[k]}</span>
            <SameOriginBar value={r} min={1} max={31} reverse />
            <b>{rank(r)}</b>
            {full && (
              <small>
                較平均 {v == null || avg == null ? "—" : signed(v - avg)}
              </small>
            )}
          </div>
        );
      })}
      <button className="wide" aria-expanded={full} onClick={() => set(!full)}>
        {full ? "收合" : "展開全部 7 項"}
      </button>
    </section>
  );
}
function Schedule({ games, title }: { games: Game[]; title: string }) {
  return (
    <section>
      <h2>{title}</h2>
      {games.length ? (
        games.map((g) => (
          <a
            className="row item"
            href={"/games/" + g.date + "/" + g.id + "/"}
            key={g.id}
          >
            <small>
              {formatShortGameDate(g.date, g.tip as string | undefined)}
            </small>
            <span>
              {g.away} @ {g.home}
            </span>
            <b>
              {g.score
                ? g.score.away + " – " + g.score.home
                : g.tip
                  ? gameTime(g.tip)
                  : "—"}
            </b>
          </a>
        ))
      ) : (
        <EmptyState />
      )}
    </section>
  );
}
const injuryStatuses: Record<string, string> = {
  out: "缺陣", questionable: "出賽存疑", doubtful: "可能缺陣",
  "day-to-day": "每日觀察", probable: "大概率出賽",
};
type Injury = TeamDetail["injured"][number] & {
  injury?: string;
  comment?: string;
  returnDate?: string;
};
function Rotation({ d, today }: { d: TeamDetail; today: boolean }) {
  const rows = today ? d.rotationToday : d.rotationFull;
  const { data } = useData("rotation-players", () => coreFile("playersIndex"));
  const byId = new Map(data?.players.map(p => [p.id, p]));
  return (
    <section>
      <div className="row">
        <h2>{today ? "可出賽輪換" : "全員健康輪換"}</h2>
        <small>分鐘　 OVR</small>
      </div>
      {rows?.length ? (
        rows.map((p) => {
          const player = byId.get(p.pid);
          return (
            <a key={p.pid} className="row item" href={"/players/" + p.pid + "/"}>
              {player && <PlayerAvatar size={36} player={player} />}
              <span className="grow">{p.name}</span>
              <span>{fmt(p.min)}</span>
              <RatingBadge value={player ? player.ovr : p.ovr} precise />
            </a>
          );
        })
      ) : (
        <EmptyState />
      )}
      {!!d.injured?.length && (
        <>
          <h3>傷兵</h3>
          {d.injured.map((p: Injury) => (
            <a
              className="row item"
              href={"/players/" + p.playerId + "/"}
              key={p.playerId}
            >
              <span className="grow">
                {p.name}
                <small>{p.injury || "詳情待更新"}</small>
                {p.returnDate && <small>預計回歸 {p.returnDate}</small>}
              </span>
              <small>{injuryStatuses[p.status?.toLowerCase()] ?? p.status}</small>
            </a>
          ))}
        </>
      )}
    </section>
  );
}
function DraftPicks({ abbr }: { abbr: string }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="teamPicks" onToggle={e => setOpen(e.currentTarget.open)}>
      <summary>未來選秀權</summary>
      {open && <PickList abbr={abbr} />}
    </details>
  );
}
function PickList({ abbr }: { abbr: string }) {
  const {data, error, retry} = useData("team-picks", () => coreFile("trade"));
  if (error) return <EmptyState retry={retry} />;
  if (!data) return <Skeleton />;
  const team = data.teams[abbr];
  if (!team) return <EmptyState />;
  const picks = [...team.picks.firsts, ...team.picks.seconds]
    .sort((a,b) => a.year - b.year || a.round - b.round);
  return (
    <>
      <small>{data.picksAsOf} 更新 · 互換權與附條件權利另列限制</small>
      {picks.map(p => <div className="pickLine" key={p.id}>
        <b>{p.year}</b>
        <div>
          <strong>{p.round === 1 ? "首輪" : "次輪"} · {p.sourceLabel ?? (p.swap ? "互換" : p.orig === abbr ? "自有" : p.orig)}</strong>
          {p.prot && <small>{p.prot}</small>}
          {p.locked && <small>{p.locked}</small>}
        </div>
      </div>)}
      {!!team.picks.outgoing?.length && <details className="pickHistory">
        <summary>已送出或受限制的自有籤</summary>
        {team.picks.outgoing.map(p => <div className="pickLine" key={p.year + "-" + p.round}>
          <b>{p.year}</b>
          <div><strong>{p.round === 1 ? "首輪" : "次輪"} · {p.note}</strong>
            {p.prot && <small>{p.prot}</small>}
          </div>
        </div>)}
      </details>}
      <a href={"/trade/" + abbr + "/"} className="wide">試算交易</a>
    </>
  );
}
function Leaders({ d }: { d: TeamDetail }) {
  const { data } = useData("rotation-players", () => coreFile("playersIndex"));
  const byId = new Map(data?.players.map(p => [p.id, p]));
  return (
    <section>
      <h2>隊內領先</h2>
      {["pts", "reb", "ast", "min"].map((k) => {
        const p = d.leaders?.[k];
        const player = p && byId.get(p.id);
        return p ? (
          <a key={k} className="row item" href={"/players/" + p.id + "/"}>
            <small>{k.toUpperCase()}</small>
            {player && <PlayerAvatar size={36} player={player} />}
            <span className="grow">{p.name}</span>
            <b>{fmt(p.value)}</b>
          </a>
        ) : null;
      })}
    </section>
  );
}
export default function TeamHubPage({ abbr }: { abbr: string }) {
  const summary = useData("teams", () => coreFile("teamsSummary")),
    details = useData("details", () => coreFile("teamsDetail"));
  const [swap, setSwap] = useState(false),
    [tab, setTab] = useFilter("team." + abbr, "overview"),
    [mode, setMode] = useTeamOutlook();
  const t = summary.data?.teams.find((t) => t.abbr === abbr),
    d = details.data?.teams[abbr];
  if (summary.error) return <EmptyState retry={summary.retry} />;
  if (!t)
    return summary.loading ? <Skeleton /> : <EmptyState>找不到球隊</EmptyState>;
  const m = t[mode];
  const offense = m.ortg == null || summary.data?.lgOrtg == null ? null : summary.data.lgOrtg + m.ortg;
  const defense = m.drtg == null || summary.data?.lgDrtg == null ? null : summary.data.lgDrtg + m.drtg;
  return (
    <article className={"hub " + tab}>
      <div className="teamhead">
        <button className="teamname" onClick={() => setSwap(true)}>
          <TeamLogo id={t.id} abbr={abbr} />
          <span>
            <strong>{t.aliases?.[0] || t.name} ⌄</strong>
            <small>
              {t.wins ?? "—"} 勝 {t.losses ?? "—"} 敗 · 傷兵 {t.nOut ?? "—"} 人
              {summary.data?.injuriesStale ? "（待更新）" : ""}
            </small>
          </span>
        </button>
        <div>
          <Segment
            items={outlookLabels}
            value={mode}
            onChange={setMode}
          />
          <div className="row power">
            <b>{mode === "today" ? "戰力" : "預計"} {rank(m.rank)} / 30</b>
            <span>淨效率 {signed(m.net)}</span>
            {mode === "today" && <span>全員健康 {signed(t.full.net)}</span>}
            {mode === "season" && <span>預測 {fmt(t.season.predWins)} 勝</span>}
          </div>
        </div>
        <div className="duo">
          {[true, false].map((off) => (
            <section key={String(off)}>
              <div className="row">
                {off ? "進攻" : "防守"}
                <strong>{rank(off ? m.offRank : m.defRank)}</strong>
              </div>
              <small>
                每百回合{off ? "得" : "失"} {fmt(off ? offense : defense)} 分
              </small>
            </section>
          ))}
        </div>
      </div>
      <div className="mobile">
        <Segment
          items={{ overview: "總覽", rotation: "輪換名單", schedule: "賽程" }}
          value={tab}
          onChange={setTab}
        />
      </div>
      {details.error && <EmptyState retry={details.retry} />}
      <div className="columns">
        <div>
          <div className="overviewPanel">
            <p className="teamActuals">本季場均得分 <b>{fmt(t.ppg)}</b>　場均失分 <b>{fmt(t.oppPpg)}</b></p>
            <Strengths team={t} />
            <DraftPicks key={abbr} abbr={abbr} />
            {d && <Leaders d={d} />}
            <a className="wide" href={"/trade/" + t.abbr + "/"}>用此隊開啟交易模擬</a>
          </div>
          {d && (
            <div className="schedulePanel">
              <Schedule title="即將開打" games={d.nextGames} />
              <Schedule title="近期賽果" games={d.recentGames} />
            </div>
          )}
        </div>
        {d ? (
          <div className="secondary">
            <div className="rotationPanel">
              <Rotation d={d} today={mode === "today"} />
            </div>
          </div>
        ) : details.loading ? (
          <Skeleton />
        ) : (
          <EmptyState />
        )}
      </div>
      {swap && (
        <BottomSheet title="切換球隊" onClose={() => setSwap(false)}>
          {summary.data?.teams.map((x) => (
            <a
              className="row item"
              key={x.id}
              href={"/teams/" + x.abbr + "/"}
              onClick={() => setSwap(false)}
            >
              <TeamLogo size={36} abbr={x.abbr} id={x.id} />
              <span className="grow">
                {x.aliases?.[0] || x.name} · {x.abbr}
              </span>
              {rank(x[mode].rank)}
            </a>
          ))}
        </BottomSheet>
      )}
    </article>
  );
}
