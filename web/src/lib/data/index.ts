import { useEffect, useState } from "react";
import type {
  ManifestCore,
  ManifestGames,
  CoreFiles,
  PlayerDetail,
} from "./types";
export * from "./types";
const cache = new Map<string, Promise<unknown>>();
export function loadJSON<T>(path: string): Promise<T> {
  const url = "/data/" + path.replace(/^\/?data\//, "");
  if (!cache.has(url))
    cache.set(
      url,
      fetch(url, {
        cache: path.startsWith("manifest-") ? "no-cache" : "default",
      })
        .then(async (r) => {
          if (!r.ok) throw Error(String(r.status));
          const data = await r.json();
          if (path.startsWith("manifest-") && data.schemaVersion !== 2)
            throw Error("資料版本不符");
          return data;
        })
        .catch((e) => {
          cache.delete(url);
          throw e;
        }),
    );
  return cache.get(url) as Promise<T>;
}
export const loadCore = () => loadJSON<ManifestCore>("manifest-core.json");
export const loadGames = () => loadJSON<ManifestGames>("manifest-games.json");
export async function coreFile<K extends keyof CoreFiles>(
  key: K,
  season?: string,
): Promise<CoreFiles[K]> {
  if (
    key === "statsPlayers" &&
    (!season || season === (await loadCore()).defaultSeason)
  ) {
    return loadJSON((await loadGames()).files.statsPlayers);
  }
  const m = await loadCore(),
    path = m.seasons[season ?? m.defaultSeason]?.files[key];
  if (!path) throw Error("無此賽季資料");
  return loadJSON(path);
}
export async function playerFile(id: string, season?: string) {
  const m = await loadGames();
  if (season && season !== m.season) {
    const stats = (await coreFile("statsPlayers", season)).players.find(
      (p) => p.id === id,
    );
    if (!stats) return null;
    return {
      id,
      season,
      seasonStats: stats.s,
      last5Stats: stats.l5,
      last10Stats: stats.l10,
      games: [],
      ovrHistory: [],
      attrTips: {},
      offDefRank: { offRank: null, defRank: null },
    } satisfies PlayerDetail;
  }
  const files = m.files,
    map = await loadJSON<Record<string, string>>(files.playerHashMap);
  const file = map[id];
  return file
    ? loadJSON<PlayerDetail>(
        file.includes("/") ? file : files.playerDir + "/" + file,
      )
    : null;
}
export function useData<T>(key: string, load: () => Promise<T>) {
  const [state, set] = useState<{ key: string; data?: T; error?: boolean }>({
    key,
  });
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let active = true;
    load().then(
      (data) => {
        if (active) set({ key, data });
      },
      () => {
        if (active) set({ key, error: true });
      },
    );
    return () => {
      active = false;
    };
  }, [key, attempt]);
  const result = state.key === key ? state : { key };
  return {
    ...result,
    loading: result.data === undefined && !result.error,
    retry: () => {
      cache.clear();
      set({ key });
      retry((i) => i + 1);
    },
  };
}
