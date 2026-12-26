import { BottomSheet, ratingColor } from "../../components";
import type { PlayerIndexItem } from "../data";
import { fmt, rank } from "../format";

export function OvrBreakdown({ pool, season, player, onClose }: {
  pool: PlayerIndexItem[];
  season: string;
  player?: PlayerIndexItem;
  onClose: () => void;
}) {
  // Count strictly lower scores. Players tied at either boundary share a percentile.
  const scores = pool.filter(p => p.ovr != null).sort((a,b) => a.ovr! - b.ovr!);
  const count = scores.length;
  const below = new Map<number, number>();
  scores.forEach((p, i) => { if (!below.has(p.ovr!)) below.set(p.ovr!, i); });
  const lower = (p: PlayerIndexItem) => below.get(p.ovr!) ?? 0;
  const hundreds = scores.filter(p => p.ovr! > 100);
  const top = scores.filter(p => 100 * lower(p) > 99 * count);
  const examples = new Set([player, scores.at(-1), top[0], hundreds[0], scores[count - hundreds.length - 1]]);
  const rows = scores.filter(p => examples.has(p)).reverse();
  return (
    <BottomSheet title="OVR 與聯盟排名" onClose={onClose}>
      <div className="ls-rating-copy">
        <p>{season} 賽季共有 <b>{count}</b> 人獲評。OVR 衡量綜合能力，100 分以上仍可拉開差距。</p>
        <div className="ovr-counts">
          <div>OVR 超過 100<b>{hundreds.length} 人</b>佔 {fmt(100 * hundreds.length / count, 2)}%</div>
          <div>贏過比例 &gt; 99%<b>{top.length} 人</b>佔 {fmt(100 * top.length / count, 2)}%</div>
        </div>
        <table className="ovr-examples">
          <thead><tr><th>聯盟</th><th>球員</th><th>OVR</th><th>贏過</th></tr></thead>
          <tbody>{rows.map(p => (
            <tr key={p.id} className={p.id === player?.id ? "ovr-focus" : undefined}>
              <td>{rank(p.ovrRank)}</td><td>{p.shortName || p.name}</td>
              <td style={{color: ratingColor(p.ovr)}}>{fmt(p.ovr)}</td>
              <td>{fmt(100 * lower(p) / count, 2)}%</td>
            </tr>
          ))}</tbody>
        </table>
        <p>「贏過」只計分數比他低的球員，再除以全聯盟獲評人數。同分不計入，篩選球隊或位置也不會改變這個比例。</p>
      </div>
    </BottomSheet>
  );
}
