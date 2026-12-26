export type Numeric = number | null | undefined;
export const fmt = (n: Numeric, d = 1) =>
  n != null && Number.isFinite(n) ? n.toFixed(d) : "—";
export const signed = (n: Numeric) => (n != null && n > 0 ? "+" : "") + fmt(n);
export const rank = (n: Numeric) => (n ? "#" + n : "—");
export const money = (n: Numeric) =>
  n == null
    ? "—"
    : n.toLocaleString("en-US", {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: 0,
      });
export const pct = (n: Numeric) =>
  n == null ? "—" : fmt(Math.abs(n) <= 1 ? n * 100 : n) + "%";
type Schedule = {
  dates: string[];
  latest: string;
  games: Record<string, { tip?: string | null }[]>;
};
export function getTaiwanGameDate(
  date: Date | string | number | Schedule = new Date(),
  now = new Date(),
): string {
  if (typeof date === "object" && "dates" in date) {
    const today = getTaiwanGameDate(now);
    let result = date.dates[0] ?? date.latest;
    for (const day of date.dates) {
      const tips = (date.games[day] ?? [])
        .flatMap((g) => (g.tip ? [Date.parse(g.tip)] : []))
        .filter(Number.isFinite);
      const local = getTaiwanGameDate(
        tips.length ? Math.min(...tips) : day + "T16:00:00Z",
      );
      if (local > today) break;
      result = day;
    }
    return result;
  }
  const d = new Date(date);
  return isNaN(+d) ? "—" : new Date(+d + 28800000).toISOString().slice(0, 10);
}
export function gameTime(iso: string, eastern = false) {
  const date = new Date(iso);
  return isNaN(+date)
    ? "—"
    : date.toLocaleTimeString("zh-TW", {
        timeZone: eastern ? "America/New_York" : "Asia/Taipei",
        hourCycle: "h23",
        hour: "2-digit",
        minute: "2-digit",
      });
}
export function formatTaiwanGameDay(
  date: string,
  tip?: string | null,
  eastern = false,
): string {
  if (eastern) return date || "—";
  if (tip) {
    const parsed = Date.parse(tip);
    if (Number.isFinite(parsed)) return getTaiwanGameDate(parsed);
  }
  return date ? getTaiwanGameDate(date + "T16:00:00Z") : "—";
}
export function formatShortGameDate(
  date: string,
  tip?: string | null,
  eastern = false,
): string {
  const d = formatTaiwanGameDay(date, tip, eastern);
  return d.length >= 10 ? `${d.slice(5, 7)}/${d.slice(8, 10)}` : d;
}
export const grade = (n: Numeric) =>
  n == null
    ? "—"
    : ["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "D-", "F"][
        [93, 87, 82, 77, 72, 68, 64, 60, 56, 52, 48, 44, -Infinity].findIndex(
          (x) => n >= x,
        )
      ];
const INJURY_STATUS_ZH: Record<string, string> = {
  out: "缺陣",
  questionable: "出賽存疑",
  doubtful: "可能缺陣",
  "day-to-day": "每日觀察",
  "day to day": "每日觀察",
  probable: "大概率出賽",
  gtd: "賽前決定",
  suspended: "禁賽",
  rest: "輪休",
};
export function translateInjuryStatus(status?: string | null): string {
  if (!status) return "";
  return INJURY_STATUS_ZH[status.trim().toLowerCase()] ?? status;
}
export function localizeOutEntry(entry: string): string {
  return entry.replace(/\s*\(([^()]+)\)\s*$/, (_, s: string) => {
    const zh = translateInjuryStatus(s);
    return `（${zh}）`;
  });
}
