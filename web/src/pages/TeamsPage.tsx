import { outlookLabels, useTeamOutlook } from "../lib/teamOutlook";
import { EmptyState, Segment, Skeleton, TeamLogo } from "../components";
import { coreFile, useData, type TeamSummaryItem } from "../lib/data";
import { fmt, signed } from "../lib/format";
import { useFilter } from "../lib/navigation";
import "../styles/lists.css";

const labels = {
  rank: "排名",
  name: "球隊",
  record: "戰績",
  wins: "預測勝場",
  net: "淨效率",
  offense: "進攻",
  defense: "防守",
  loss: "傷病影響",
  out: "傷兵",
};
type Key = keyof typeof labels;
const ascending = ["rank", "name", "defense"];

export function TeamsPage() {
  const [mode, setMode] = useTeamOutlook();
  const [sort, setSort] = useFilter<{ key: Key; asc: boolean }>("ls-teams-outlook", {
    key: "rank",
    asc: true,
  });
  const { data, error, retry } = useData("ls-teams", () =>
    coreFile("teamsSummary"),
  );
  if (error) return <EmptyState retry={retry} />;
  if (!data) return <Skeleton />;
  const key = sort.key === "wins" && mode !== "season" ? "rank" : sort.key;
  const asc = key !== sort.key || sort.asc;
  const columns = (Object.keys(labels) as Key[]).filter(
    (k) => k !== "wins" || mode === "season",
  );
  function row(t: TeamSummaryItem) {
    const r = t[mode];
    const loss =
      t.full.net == null || t.today.net == null
        ? null
        : t.today.net - t.full.net;
    const values = {
      rank: r.rank,
      name: t.abbr,
      record:
        t.wins == null || t.losses == null
          ? null
          : t.wins / Math.max(1, t.wins + t.losses),
      net: r.net,
      offense: r.ortg,
      defense: r.drtg,
      loss,
      out: t.nOut,
      wins: t.season.predWins,
    };
    return { t, r, loss, value: values[key] };
  }
  const rows = data.teams.map(row).sort((a, b) => {
    const x = a.value,
      y = b.value;
    if (x == null || y == null) return Number(x == null) - Number(y == null);
    return (
      (asc ? 1 : -1) * (x < y ? -1 : x > y ? 1 : 0) ||
      (a.r.rank ?? 31) - (b.r.rank ?? 31)
    );
  });
  return (
    <div className="ls-page">
      <div className="ls-top">
        <div>
          <h1>球隊戰力</h1>
          <p className="outlookNote">{mode === "today"
            ? "看目前能上場的陣容，按每百回合淨勝分排名。"
            : "考量目前戰績和傷兵回歸，按預測總勝場排名。"}</p>
        </div>
        <Segment items={outlookLabels} value={mode} onChange={next => {
          if (next !== mode) {
            setMode(next);
            setSort({ key: "rank", asc: true });
          }
        }} />
      </div>
      {data.injuriesStale && <p>傷病資料尚未更新</p>}
      <div className="ls-teams" data-season={mode === "season"}>
        <div className="ls-team ls-head">
          {columns.map((k) => (
            <button
              key={k}
              aria-pressed={key === k}
              className={"ls-" + k}
              onClick={() =>
                setSort({
                  key: k,
                  asc: k === key ? !asc : ascending.includes(k),
                })
              }
            >
              {k === "rank" ? (
                <>
                  <span className="ls-wide">排名</span>
                  <span className="ls-small">#</span>
                </>
              ) : k === "wins" ? (
                <>
                  <span className="ls-wide">預測勝場</span>
                  <span className="ls-small">預勝</span>
                </>
              ) : (
                labels[k]
              )}
              {key === k && (asc ? "↑" : "↓")}
            </button>
          ))}
        </div>
        {rows.map(({ t, r, loss }) => {
          const record = (t.wins ?? "—") + "–" + (t.losses ?? "—");
          return (
            <a
              key={t.id}
              className="ls-team ls-link"
              href={"/teams/" + t.abbr + "/"}
            >
              <span className="teamPosition">{r.rank ?? "—"}</span>
              <span className="ls-name">
                <TeamLogo id={t.id} abbr={t.abbr} size={32} />
                <span>
                  {t.aliases?.at(-1) || t.abbr}
                  <small>
                    <span className="ls-wide">{t.abbr}</span>
                    <span className="ls-small">{record}</span>
                  </small>
                </span>
              </span>
              <span className="ls-record">{record}</span>
              {mode === "season" && <strong className="primaryPower">{fmt(t.season.predWins)}</strong>}
              <span className={mode === "today" ? "primaryPower" : "ls-net"} data-positive={(r.net ?? 0) > 0}>{signed(r.net)}</span>
              <span>
                <span className="ls-wide">
                  {fmt(
                    r.ortg == null || data.lgOrtg == null
                      ? null
                      : data.lgOrtg + r.ortg,
                  )}{" "}
                </span>
                #{r.offRank ?? "—"}
              </span>
              <span>
                <span className="ls-wide">
                  {fmt(
                    r.drtg == null || data.lgDrtg == null
                      ? null
                      : data.lgDrtg + r.drtg,
                  )}{" "}
                </span>
                #{r.defRank ?? "—"}
              </span>
              <span className="ls-loss">{signed(loss)}</span>
              <span className="ls-out">{t.nOut ?? "—"}</span>
            </a>
          );
        })}
      </div>
      <small className="ls-note">
        攻防排名以每百回合效率計算，防守越低越好。
        <span className="ls-wide">
          傷病影響為即戰力減去全員健康時的淨效率，正值代表目前輪替的預估表現較好。
        </span>
      </small>
    </div>
  );
}
export default TeamsPage;
