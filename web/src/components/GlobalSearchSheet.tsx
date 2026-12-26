import { useState } from "react";
import { coreFile, useData } from "../lib/data";
import { recent } from "../lib/navigation";
import { rank } from "../lib/format";
import { BottomSheet, EmptyState, PlayerAvatar, TeamLogo, RatingBadge, Skeleton } from ".";
const teams: Record<string, string> = {
  ATL: "老鷹",
  BOS: "塞爾提克 綠衫軍 超賽",
  BKN: "籃網",
  CHA: "黃蜂",
  CHI: "公牛",
  CLE: "騎士",
  DAL: "獨行俠 小牛",
  DEN: "金塊",
  DET: "活塞",
  GSW: "勇士",
  HOU: "火箭",
  IND: "溜馬",
  LAC: "快艇",
  LAL: "湖人",
  MEM: "灰熊",
  MIA: "熱火",
  MIL: "公鹿",
  MIN: "灰狼",
  NOP: "鵜鶘",
  NYK: "尼克",
  OKC: "雷霆",
  ORL: "魔術",
  PHI: "七六人 76人",
  PHX: "太陽",
  POR: "拓荒者",
  SAC: "國王",
  SAS: "馬刺",
  TOR: "暴龍",
  UTA: "爵士",
  WAS: "巫師",
};
const stars: Record<string, string> = {
  "lebron james": "詹姆斯 詹皇 老詹 姆斯 LBJ",
  "stephen curry": "柯瑞 咖哩 庫里",
  "nikola jokic": "約基奇 小丑 約老師",
  "luka doncic": "唐西奇 東契奇 胖奇",
  "kevin durant": "杜蘭特 KD",
  "giannis antetokounmpo": "字母哥",
  "victor wembanyama": "文班亞馬 斑馬",
  "shai gilgeous-alexander": "亞歷山大 SGA",
  "jayson tatum": "塔圖姆 泰坦",
  "james harden": "哈登 大鬍子",
  "anthony davis": "戴維斯 濃眉",
  "anthony edwards": "愛德華茲 蟻人",
  "joel embiid": "恩比德 鉛筆",
  "kawhi leonard": "雷納德 可愛",
  "jimmy butler": "巴特勒 吉巴",
  "kyrie irving": "厄文 歐文",
};
const norm = (s: string) =>
  s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
export default function GlobalSearchSheet({
  onClose,
}: {
  onClose: () => void;
}) {
  const [q, set] = useState("");
  const players = useData("index", () => coreFile("playersIndex")),
    clubs = useData("teams", () => coreFile("teamsSummary"));
  const term = norm(q.trim());
  function relevance(name: string, abbr: string, aliases: (string | undefined)[], team = "") {
    const full = norm(name);
    if (!term || full === term) return 0;
    if (full.startsWith(term)) return 1;
    if (norm(abbr) === term || (term.length > 1 && norm(abbr).startsWith(term))) return 2;
    if (aliases.some((alias) => alias && norm(alias).split(" ").includes(term))) return 3;
    if (norm([full, abbr, ...aliases].join(" ")).includes(term)) return 4;
    return norm(team).includes(term) ? 5 : Infinity;
  }
  const all = [
    ...(clubs.data?.teams ?? []).map((t) => ({
      href: "/teams/" + t.abbr + "/",
      text: t.name,
      avatar: <TeamLogo id={t.id} abbr={t.abbr} size={36} />,
      ovr: 0,
      score: relevance(t.name, t.abbr, [teams[t.abbr], ...(t.aliases ?? [])]),
      badge: t.abbr + " · " + rank(t.season?.rank),
    })),
    ...(players.data?.players ?? []).map((p) => ({
      href: "/players/" + p.id + "/",
      text: [p.name, p.teamAbbr].filter(Boolean).join(" · "),
      avatar: <PlayerAvatar player={p} size={36} />,
      ovr: p.ovr ?? 0,
      score: relevance(p.name, p.name.split(/[ -]/).map((word) => word[0]).join(""),
        [p.shortName, stars[norm(p.name)], ...(p.aliases ?? [])], p.teamAbbr),
      badge: <RatingBadge value={p.ovr} />,
    })),
  ];
  const results = term
    ? all.filter((a) => Number.isFinite(a.score))
        .sort((a, b) => a.score - b.score || b.ovr - a.ovr)
        .slice(0, 20)
    : recent().flatMap((h) => all.filter((a) => a.href === h));
  return (
    <BottomSheet title="全域搜尋" onClose={onClose}>
      <input
        type="search"
        placeholder="姓名、別名或球隊"
        aria-label="搜尋球員或球隊"
        value={q}
        onChange={(e) => set(e.target.value)}
      />
      {!term && <h3>最近查看</h3>}
      {results.map((r) => (
        <a className="row item" href={r.href} onClick={onClose} key={r.href}>
          {r.avatar}
          <span className="grow">{r.text}</span>
          <span>{r.badge}</span>
        </a>
      ))}
      {[players, clubs].map((x, i) =>
        x.error ? <EmptyState key={i} retry={x.retry} /> : null,
      )}
      {players.loading || clubs.loading ? (
        <Skeleton />
      ) : (
        !results.length && (
          <EmptyState>{term ? "沒有符合的結果" : "還沒有查看紀錄"}</EmptyState>
        )
      )}
    </BottomSheet>
  );
}
