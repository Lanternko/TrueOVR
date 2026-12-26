import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { useOnline } from "../lib/pwa";
const Search = lazy(() => import("./GlobalSearchSheet"));
const tabs = [
  ["home", "首頁", "M3 10 12 3l9 7v11h-6v-7H9v7H3z"],
  ["games", "賽程", "M3 5h18v16H3zM7 2v6m10-6v6M3 11h18"],
  ["teams", "球隊", "M4 5l8-3 8 3v7q0 6-8 10-8-4-8-10zM8 10h8m-8 4h5"],
  ["players", "球員", "M7 7a5 5 0 1 0 10 0a5 5 0 1 0-10 0M3 22q0-8 9-8t9 8"],
  ["trade", "交易", "M2 7h19l-5-5M22 17H3l5 5"],
];
export function BottomTabBar({ active }: { active: string }) {
  return (
    <nav aria-label="主要導覽">
      {tabs.map(([k, label, d]) => (
        <a
          key={k}
          data-tab=""
          href={k === "home" ? "/" : "/" + k + "/"}
          aria-current={active === k ? "page" : undefined}
        >
          <svg aria-hidden viewBox="0 0 24 24">
            <path d={d} />
          </svg>
          {label}
        </a>
      ))}
    </nav>
  );
}
export function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24">
      <circle cx="10" cy="10" r="7" />
      <path d="m15 15 6 6" />
    </svg>
  );
}
export function TopHeader({
  active,
  open,
}: {
  active: string;
  open: () => void;
}) {
  return (
    <header>
      <div className="row">
        <a className="brand" href="/" aria-label="TrueOVR 首頁">
          <span className="brandMark" aria-hidden />
          <span>TrueOVR</span>
        </a>
        <BottomTabBar active={active} />
        <div className="headerTools">
          <button className="globalFind" onClick={open} aria-label="搜尋球員或球隊">
            <SearchIcon />
            <span>搜尋球員、球隊</span>
            <kbd>/</kbd>
          </button>
          <button className="appearance" aria-label="切換深色與淺色外觀" title="切換深色與淺色外觀" onClick={() => {
            const detail = document.documentElement.dataset.theme === "light" ? "dark" : "light";
            window.dispatchEvent(new CustomEvent("trueovr:theme", { detail }));
          }}>
            <svg className="sun" aria-hidden viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
            <svg className="moon" aria-hidden viewBox="0 0 24 24"><path d="M21.1 13.5a9.25 9.25 0 0 1-10.6-10.6A9.25 9.25 0 1 0 21.1 13.5Z" /></svg>
          </button>
        </div>
      </div>
    </header>
  );
}
export function AppShell({
  active,
  children,
}: {
  active: string;
  children: ReactNode;
}) {
  const [search, set] = useState(false);
  const online = useOnline();
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (
        e.key === "/" &&
        !document.querySelector("dialog[open]") &&
        !(e.target as HTMLElement).closest(
          "input,textarea,select,[contenteditable]",
        )
      ) {
        e.preventDefault();
        set(true);
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  return (
    <>
      <TopHeader active={active} open={() => set(true)} />
      <main>
        {!online && (
          <p className="offline" role="status">
            離線中，顯示上次的資料
          </p>
        )}
        {children}
      </main>
      {search && (
        <Suspense>
          <Search onClose={() => set(false)} />
        </Suspense>
      )}
    </>
  );
}
