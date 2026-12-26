import { useSyncExternalStore } from "react";
import { route } from "./navigation";

const REFRESH_AFTER = 30 * 60 * 1000;

function subscribe(update: () => void) {
  window.addEventListener("online", update);
  window.addEventListener("offline", update);
  return () => {
    window.removeEventListener("online", update);
    window.removeEventListener("offline", update);
  };
}
export const useOnline = () =>
  useSyncExternalStore(subscribe, () => navigator.onLine);

export function startApp() {
  if ("serviceWorker" in navigator) {
    const firstVisit = !navigator.serviceWorker.controller;
    navigator.serviceWorker.register("/sw.js").catch(() => {});
    // The first page loads before the worker exists, so hand over what it already fetched.
    if (firstVisit)
      navigator.serviceWorker.addEventListener(
        "controllerchange",
        () =>
          navigator.serviceWorker.controller?.postMessage({
            keep: performance.getEntriesByType("resource").map((r) => r.name),
          }),
        { once: true },
      );
  }
  // A home screen app has no reload button and iOS can resume it days later.
  if (!matchMedia("(display-mode: standalone)").matches) return;
  let hiddenAt = 0;
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) hiddenAt = Date.now();
    else if (
      hiddenAt &&
      Date.now() - hiddenAt > REFRESH_AFTER &&
      navigator.onLine &&
      route().section !== "trade" // keep an unfinished trade
    )
      location.reload();
  });
}
