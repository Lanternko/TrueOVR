import { fmt } from "../format";
import type { StatLine } from "../data";
import schema from "./metrics.json";

export const groups = schema.map(({ fields, ...group }) => ({
  ...group,
  columns: Object.fromEntries(Object.entries(fields).map(([key, label]) => [
    group.source + "." + key, label as string,
  ])),
}));
// Starting direction describes the desirable end of each metric. A second tap reverses it.
export function lowerIsBetter(key: string) {
  return /^(tov|pf|advanced\.DEF_RATING|pt-Drives\.DRIVE_TOV(_PCT)?|syn-\w+\.TOV_POSS_PCT|(rim|three)\.(PLUSMINUS|LT_06_PCT|FG3_PCT))$/.test(key);
}

export function minimumSample(key: string) {
  const [source, field] = key.split(".");
  if (!field) return;
  const threshold = (count: string, label: string, min = 25) =>
    ({ key: source + "." + count, label, min });
  if (source === "advanced" && field !== "POSS") return threshold("POSS", "在場回合", 250);
  if (!/(_PCT|PLUSMINUS|FREQ|PPP)$|^PTS_PER_|^AVG_/.test(field)) return;
  if (source === "rim") return threshold("FGA_LT_06", "護框次數");
  if (source === "three") return threshold("FG3A", "防守三分次數");
  if (source.startsWith("syn-")) return field.endsWith("FG_PCT")
    ? threshold("FGA", "出手") : threshold("POSS", "回合");
  if (source === "pt-Drives") return field === "DRIVE_FG_PCT"
    ? threshold("DRIVE_FGA", "切入出手") : threshold("DRIVES", "切入次數");
  if (source === "pt-CatchShoot" || source === "pt-PullUpShot") {
    const prefix = source === "pt-CatchShoot" ? "CATCH_SHOOT_" : "PULL_UP_";
    return field.endsWith("FG3_PCT") ? threshold(prefix + "FG3A", "三分出手")
      : threshold(prefix + "FGA", "出手");
  }
  if (source === "pt-Passing") return threshold("PASSES_MADE", "傳球次數");
  if (source === "pt-Possessions") {
    const zone = field.match(/^PTS_PER_(ELBOW|POST|PAINT)_TOUCH$/)?.[1];
    return zone ? threshold(zone + "_TOUCHES", "該區觸球") : threshold("TOUCHES", "觸球");
  }
}
export function metric(key: string, value?: number | null) {
  if (value == null) return "—";
  if (key.endsWith(".PLUSMINUS")) return fmt(value * 100, 1) + " pp";
  if (/_PCT$|\.(PIE|FREQ)$/.test(key)) return fmt(value * 100, 1) + "%";
  if (/\.PTS_PER_|\.PPP$/.test(key)) return fmt(value, 3);
  if (/\.AVG_|\.AST_TO$|\.PACE$/.test(key)) return fmt(value, 2);
  return fmt(value, /_RATING$|\.AST_RATIO$|\.TIME_OF_POSS$/.test(key) ? 1 : 0);
}
export function SeasonMetrics({ values, sources }: { values?: StatLine; sources?: string[] }) {
  if (!values) return null;
  const season = new URLSearchParams(location.search).get("season") || "2026-27";
  const available = groups.filter(g => (!sources || sources.includes(g.source)) &&
    Object.keys(g.columns).some(k => values[k] != null));
  if (!available.length) return null;
  return <div className="player-metrics">
    <h2>{sources ? "相關實績" : "進階與追蹤"} <small>整季累計 · NBA / Synergy</small></h2>
    {available.map(g => (
      <details key={g.source}>
        <summary>{g.title}<span>{Object.entries(g.columns).slice(0, 2).map(([key, title]) =>
          <span key={key}>{title} <b>{metric(key, values[key])}</b></span>)}</span></summary>
        <p>{g.note}</p>
        <dl>{Object.entries(g.columns).map(([key, title]) =>
          <div key={key}><dt>{title}</dt><dd>{metric(key, values[key])}</dd></div>)}</dl>
        <a href={`/players/?view=stats&season=${season}&group=${g.source}`}>比較全聯盟{g.title} ›</a>
      </details>
    ))}
  </div>;
}
