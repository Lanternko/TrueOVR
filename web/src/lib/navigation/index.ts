import { useState, useEffect } from "react";
export function pref(key: string, fallback = "") {
  try {
    const stored = localStorage.getItem("bbac." + key);
    if (key === "teamsView3" && stored === "c") {
      save(key, "full");
      return "full";
    }
    return stored ?? fallback;
  } catch {
    return fallback;
  }
}
export function save(key: string, value: string) {
  try {
    localStorage.setItem("bbac." + key, value);
  } catch {}
}
export function usePreference(key: string, initial: string) {
  const [value, set] = useState(() => pref(key, initial));
  return [
    value,
    (v: string) => {
      set(v);
      save(key, v);
    },
  ] as const;
}
export function useFilter<T>(key: string, initial: T) {
  const [value, set] = useState<T>(() => {
    try {
      return (
        JSON.parse(sessionStorage.getItem("bbac.filter." + key) ?? "null") ??
        initial
      );
    } catch {
      return initial;
    }
  });
  useEffect(() => {
    try {
      sessionStorage.setItem("bbac.filter." + key, JSON.stringify(value));
    } catch {}
  }, [key, value]);
  return [value, set] as const;
}
const legacy: Record<string, string> = {
  "#rank": "/teams/",
  "#team": "/teams/",
  "#games": "/games/",
  "#trade": "/trade/",
  "/stats": "/players/?view=stats",
  "/scout": "/",
  "/2025-26.html": "/players/?season=2025-26",
  "/teams.html": "/teams/",
};
function normalize(href: string) {
  const url = new URL(href, location.origin);
  const path = url.pathname.replace(/\/$/, "");
  const target = legacy[url.hash] || legacy[path];
  if (target) {
    const next = new URL(target, location.origin);
    url.searchParams.forEach((v, k) => {
      if (!next.searchParams.has(k) && k !== "spa") next.searchParams.set(k, v);
    });
    return next.pathname + next.search;
  }
  return (
    path.replace(/^\/rank(?=\/|$)/, "/teams") + "/" + url.search + url.hash
  );
}
let pending = new URLSearchParams(location.search).get("spa");
try {
  pending = sessionStorage.getItem("bbac.spa") || pending;
  sessionStorage.removeItem("bbac.spa");
} catch {}
history.scrollRestoration = "manual";
history.replaceState(
  history.state,
  "",
  normalize(pending?.match(/^\/(?![\/\\])/) ? pending : location.href),
);
export function route() {
  const [section = "home", id, gameId] = location.pathname
    .split("/")
    .filter(Boolean);
  return {
    section,
    id,
    gameId,
    query: new URLSearchParams(location.search),
    key: location.pathname + location.search,
  };
}
export function recent(): string[] {
  try {
    const a = JSON.parse(pref("recent", "[]"));
    return Array.isArray(a) ? a.filter((x) => typeof x === "string") : [];
  } catch {
    return [];
  }
}
// Keep list filters and scroll offsets separate from detail history entries.
const tabLists = new Map<string, { url: string; state: unknown }>();
export function navigate(path: string, fromTab = false) {
  const { section, id, gameId, key } = route();
  if (!id || (section === "games" && !gameId)) {
    const { lsFilters, lsX } = history.state ?? {};
    tabLists.set(section, { url: key, state: { lsFilters, lsX } });
  }
  const target = normalize(path);
  const saved = fromTab ? tabLists.get(target.split("/")[1]) : undefined;
  history.replaceState({ ...history.state, y: scrollY }, "");
  history.pushState(saved?.state ?? {}, "", saved?.url ?? target);
  dispatchEvent(new PopStateEvent("popstate"));
}
export function useRoute() {
  const [current, set] = useState(route);
  useEffect(() => {
    const update = () => {
      history.replaceState(history.state, "", normalize(location.href));
      set(route());
    };
    const click = (e: MouseEvent) => {
      const a = e.target instanceof Element ? e.target.closest("a") : null;
      if (
        a &&
        a.origin === location.origin &&
        !a.target &&
        !a.download &&
        !e.defaultPrevented &&
        e.button === 0 &&
        !e.metaKey &&
        !e.altKey &&
        !e.ctrlKey &&
        !e.shiftKey
      ) {
        e.preventDefault();
        navigate(a.href, a.hasAttribute("data-tab"));
      }
    };
    window.addEventListener("popstate", update);
    document.addEventListener("click", click);
    return () => {
      window.removeEventListener("popstate", update);
      document.removeEventListener("click", click);
    };
  }, []);
  useEffect(() => {
    if (current.id && ["teams", "players"].includes(current.section)) {
      save(
        "recent",
        JSON.stringify(
          [...new Set([location.pathname, ...recent()])].slice(0, 8),
        ),
      );
      if (current.section === "teams") save("lastTeam", current.id);
    }
    const y = history.state?.y ?? 0;
    const observer = new ResizeObserver(() => {
      window.scrollTo(0, y);
      if (Math.abs(scrollY - y) < 2) observer.disconnect();
    });
    observer.observe(document.body);
    const stop = () => observer.disconnect();
    const timer = setTimeout(stop, 5000);
    window.addEventListener("touchstart", stop);
    window.addEventListener("wheel", stop);
    return () => {
      clearTimeout(timer);
      stop();
      window.removeEventListener("touchstart", stop);
      window.removeEventListener("wheel", stop);
    };
  }, [current]);
  return current;
}
