import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { fmt, type Numeric } from "../lib/format";
import { type PlayerIndexItem } from "../lib/data";
export function ratingColor(n: Numeric) {
  if (n == null) return "var(--text-muted)";
  return n > 100 ? "var(--rating-peak, var(--accent))" : n >= 80 ? "var(--text-primary)" : "var(--text-secondary)";
}
export function RatingBadge({
  value,
  main = false,
  precise = false,
}: {
  value: Numeric;
  main?: boolean;
  precise?: boolean;
}) {
  return (
    <b
      className={main ? "ovr" : "rating"}
      style={{ color: main ? "var(--accent)" : ratingColor(value) }}
    >
      {precise ? fmt(value) : fmt(value, 0)}
    </b>
  );
}
export function SameOriginBar({
  value,
  min = 0,
  max = 100,
  reverse = false,
  marker,
}: {
  value: Numeric;
  min?: number;
  max?: number;
  reverse?: boolean;
  marker?: number;
}) {
  function scale(v: number) {
    const x = (v - min) / (max - min);
    return Math.max(0, Math.min(1, reverse ? 1 - x : x)) * 100 + "%";
  }
  return (
    <span className="track" aria-hidden>
      <i style={{ width: value == null ? 0 : scale(value) }} />
      {marker != null && <em style={{ left: scale(marker) }} />}
    </span>
  );
}
export function EmptyState({
  children = "暫無資料",
  retry,
}: {
  children?: ReactNode;
  retry?: () => void;
}) {
  return (
    <div className="empty" role="status">
      {retry ? (navigator.onLine ? "載入失敗" : "連線後才能看這頁") : children}
      {retry && <button onClick={retry}>重試</button>}
    </div>
  );
}
export function Skeleton() {
  return (
    <div aria-label="載入中" role="status" className="skeleton">
      {[1, 2, 3, 4, 5].map((i) => (
        <div key={i} />
      ))}
    </div>
  );
}
function Avatar({
  src,
  label,
  size,
  dy = 0,
  logo = false,
}: {
  src?: string | null;
  label: string;
  size: number;
  dy?: number;
  logo?: boolean;
}) {
  const [failed, set] = useState("");
  return (
    <span className={logo ? "avatar teamLogo" : "avatar"} style={{ width: size, height: size }}>
      {src && src !== failed ? (
        <img
          alt=""
          src={src}
          onError={() => set(src)}
          style={{ transform: "translateY(" + dy + "%)" }}
        />
      ) : (
        label
      )}
    </span>
  );
}
export function PlayerAvatar({
  player: p,
  size = 60,
}: {
  player: PlayerIndexItem;
  size?: number;
}) {
  return (
    <Avatar
      size={size}
      src={p.headshot ? new URL(p.headshot, location.origin).href : null}
      dy={Math.max(0, 76 - (p.ey ?? 76)) / 1.9}
      label={p.name
        .split(" ")
        .map((s) => s[0])
        .slice(0, 2)
        .join("")}
    />
  );
}
export function TeamLogo({
  id,
  abbr,
  size = 48,
}: {
  id: string;
  abbr: string;
  size?: number;
}) {
  return (
    <Avatar
      size={size}
      logo
      label={abbr}
      src={
        id
          ? "https://cdn.nba.com/logos/nba/" + id + "/primary/L/logo.svg"
          : null
      }
    />
  );
}
export function BottomSheet({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const d = ref.current!;
    d.showModal();
    d.querySelector("input")?.focus();
    return () => {
      d.getAnimations().forEach((animation) => animation.cancel());
      d.close();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={onClose}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
    >
      <section>
        <div className="row">
          <h2>{title}</h2>
          <button aria-label="關閉" onClick={onClose}>
            <svg aria-hidden viewBox="0 0 24 24"><path d="m6 6 12 12M18 6 6 18" /></svg>
          </button>
        </div>
        {children}
      </section>
    </dialog>
  );
}
export function Segment({
  items,
  value,
  onChange,
}: {
  items: Record<string, string>;
  value: string;
  onChange: (key: string) => void;
}) {
  return (
    <div className="segment">
      {Object.entries(items).map(([k, label]) => (
        <button key={k} aria-pressed={value === k} onClick={() => onChange(k)}>
          {label}
        </button>
      ))}
    </div>
  );
}
