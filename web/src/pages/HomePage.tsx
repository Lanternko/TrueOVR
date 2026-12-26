import { useState } from "react";
import { EmptyState, PlayerAvatar, Segment, Skeleton, TeamLogo } from "../components";
import { coreFile, loadCore, loadGames, loadJSON, useData, type PlayerIndexItem } from "../lib/data";
import { fmt, formatShortGameDate, gameTime, getTaiwanGameDate, signed } from "../lib/format";
import { outlookLabels, useTeamOutlook } from "../lib/teamOutlook";
import type { Schedule } from "./GamesPage";
import "../styles/home.css";

function More({ label, href }: { label: string; href: string }) {
  return <a className="more" href={href}>{label}<svg aria-hidden viewBox="0 0 24 24"><path d="m9 5 7 7-7 7" /></svg></a>;
}

function Scoreboard() {
  const { data, error, retry } = useData("home-games", async () =>
    loadJSON<Schedule>((await loadGames()).files.gamesToday),
  );
  if (error) return <EmptyState retry={retry} />;
  if (!data) return <div className="homeLoading" />;
  const day = getTaiwanGameDate(data);
  const games = data.games[day] ?? [];
  return (
    <div className="scoreboard">
      <div className="row">
        <h2>單日賽事 <small>{formatShortGameDate(day, games[0]?.tip)} 台灣時間</small></h2>
        <More href={"/games/" + day + "/"} label="完整賽程" />
      </div>
      <div className="matchStrip">
        {games.length === 0 && <p>當日沒有比賽</p>}
        {games.map(g => (
          <a key={g.id} href={"/games/" + day + "/" + g.id + "/"} className="homeMatch">
            <span className="matchSides">
              {(["away", "home"] as const).map(side => {
                const team = g[side];
                return <span key={side} className="row" data-lost={g.status === "final" && g.winner && team !== g.winner}>
                  <TeamLogo id={data.teams[team]?.id} abbr={team} size={27} />
                  <strong className="grow">{team}</strong>
                  <b>{g.score?.[side] ?? ""}</b>
                </span>;
              })}
            </span>
            <small className={g.status === "live" ? "inGame" : ""}>
              {g.status === "final" ? "完賽" : g.status === "live" ? g.live?.txt?.replace(/^Half(?:time)?$/i, "中場") || "進行中" : g.tip ? gameTime(g.tip) : "未定"}
            </small>
          </a>
        ))}
      </div>
    </div>
  );
}

type Player = PlayerIndexItem;
function Spotlight({ players, cutoff, season }: { players: Player[]; cutoff: string; season: string }) {
  const [choice, select] = useState(0);
  const rated = players.filter(p => p.ovr != null).sort((a,b) => (b.ovr ?? 0) - (a.ovr ?? 0));
  const top = rated.slice(0,5);
  const player = top[choice] ?? top[0];
  if (!player) return <EmptyState>本季評分尚未公布</EmptyState>;
  const [first, ...last] = player.name.split(" ");
  const name = last.join(" ") || first;
  return (
    <div className="spotlight">
      <a href={"/players/" + player.id + "/"} className="cover">
        {player.teamId && <span className="stamp" aria-hidden>
          <TeamLogo id={player.teamId} abbr={player.teamAbbr} size={500} />
        </span>}
        {player.headshot && <img key={player.id} className="coverPhoto" src={player.headshot} alt=""
          onError={e => { e.currentTarget.hidden = true; }} />}
        <div className="featureText">
          <div className="featureTag">
            <strong>聯盟第 {player.ovrRank} 名</strong><span>{season}　{player.teamAbbr} · {player.pos}</span>
          </div>
          <h1 data-length={name.length > 14 ? "xl" : name.length > 11 ? "long" : "regular"}>
            <span>{last.length ? first : ""}</span>{name}
          </h1>
          <div className="featureStats">
            <span><b>{fmt(player.ovr)}</b>OVR</span>
            <span><b>{fmt(player.pts)}</b>得分</span>
            <span><b>{fmt(player.reb)}</b>籃板</span>
            <span><b>{fmt(player.ast)}</b>助攻</span>
          </div>
          <span className="profileLink">球員檔案 <svg aria-hidden viewBox="0 0 24 24"><path d="M3 12h17m-7-7 7 7-7 7" /></svg></span>
        </div>
      </a>
      <div className="coverSelector">
        <div className="row">
          <h2>OVR 前五名</h2>
          <More href="/players/" label="球員榜" />
        </div>
        <div role="group" aria-label="切換焦點球員" className="coverChoices">
          {top.map((p,i) => (
            <button key={p.id} aria-pressed={i === choice} aria-label={p.name + " OVR " + fmt(p.ovr)} onClick={() => select(i)}>
              <span className="order">{String(p.ovrRank).padStart(2, "0")}</span>
              <PlayerAvatar player={p} size={38} />
              <span className="grow">{p.name}<small>{p.teamAbbr} · {p.pos}</small></span>
              <b>{fmt(p.ovr)}</b>
            </button>
          ))}
        </div>
        <small className="ratingDate">評分更新 {cutoff} · {rated.length} 人</small>
      </div>
    </div>
  );
}

const stats = {pts: "得分", reb: "籃板", ast: "助攻"};
function StatLeaders({ players }: { players: Player[] }) {
  const [stat, setStat] = useState<keyof typeof stats>("pts");
  const top = players.filter(p => (p.gp ?? 0) >= 10 && p[stat] != null)
    .sort((a,b) => (b[stat] ?? 0) - (a[stat] ?? 0)).slice(0, 5);
  return (
    <div className="homeBoard">
      <div className="row"><h2>場均領先 <small>出賽 10 場以上</small></h2>
        <More label="完整數據" href={"/players/?view=stats&sort=" + stat} /></div>
      <Segment items={stats} value={stat} onChange={key => setStat(key as keyof typeof stats)} />
      {top.map((p,i) => (
        <a className="row item" key={p.id} href={"/players/" + p.id + "/"}>
          <span className="order">{i+1}</span><PlayerAvatar player={p} size={37} />
          <strong className="grow">{p.name}</strong>
          <small>{p.teamAbbr}</small><b>{fmt(p[stat])}</b>
        </a>
      ))}
    </div>
  );
}

function TeamLeaders() {
  const [mode, setMode] = useTeamOutlook();
  const {data, error, retry} = useData("home-teams", () => coreFile("teamsSummary"));
  if (error) return <EmptyState retry={retry} />;
  if (!data) return <Skeleton />;
  const teams = [...data.teams].sort((a,b) => (a[mode].rank ?? 31) - (b[mode].rank ?? 31));
  return (
    <div className="homeBoard">
      <div className="row">
        <h2>球隊戰力 <small>{mode === "today" ? "每百回合淨勝分" : "預測勝場"}</small></h2>
        <More label="全聯盟" href="/teams/" />
      </div>
      <Segment items={outlookLabels} value={mode} onChange={setMode} />
      {teams.slice(0,5).map(t => (
        <a className="row item" key={t.abbr} href={"/teams/" + t.abbr + "/"}>
          <span className="order">{t[mode].rank}</span>
          <TeamLogo id={t.id} abbr={t.abbr} size={37} />
          <strong className="grow">{t.aliases?.[0] || t.name}</strong>
          <small>{t.wins}–{t.losses}</small>
          <b>{mode === "today" ? signed(t.today.net) : fmt(t.season.predWins)}</b>
        </a>
      ))}
    </div>
  );
}

export default function HomePage() {
  const { data, error, retry } = useData("home", async () => {
    const [index, manifest] = await Promise.all([coreFile("playersIndex"), loadCore()]);
    const season = manifest.defaultSeason;
    return {players: index.players, season, cutoff: manifest.seasons[season].ratingsCutoff};
  });
  return (
    <div className="home">
      {error ? <EmptyState retry={retry} /> : data ? <Spotlight {...data} /> : <Skeleton />}
      <Scoreboard />
      <div className="homeBoards">
        {data && <StatLeaders players={data.players} />}
        {data && <TeamLeaders />}
      </div>
    </div>
  );
}
