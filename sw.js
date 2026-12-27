// Built by the plugin in vite.config.ts, which fills in the version and file list.
const SHELL = "shell-15dfdfcdd8";
const DATA = "data-v1";
const FILES = ["/","/trueovr.svg","/manifest.webmanifest","/assets/GamesPage-BfU_1kWi.css","/assets/GamesPage-DWTIpKCz.js","/assets/GlobalSearchSheet-nOWnxm84.js","/assets/HomePage-Cd2LFpLH.js","/assets/HomePage-DQ_Q2IWY.css","/assets/PlayerProfilePage-BtHG9w7p.js","/assets/PlayerProfilePage-CWBTjmsg.css","/assets/PlayersPage-B3MrtT2i.js","/assets/PlayersPage-D5IpyGtP.css","/assets/TeamHubPage-BhVfaGW8.css","/assets/TeamHubPage-DmiTbs1S.js","/assets/TeamsPage-wlSWVqvf.js","/assets/TradePage-BNB13LSh.js","/assets/TradePage-BxJ3P8u0.css","/assets/index-BWmMy5qE.js","/assets/index-BfMI3dHF.js","/assets/index-L_2Ko1MH.css","/assets/lists-DwlD3Njm.css","/assets/players-BEhory09.css","/assets/players-aQtwCFdE.js","/assets/teamOutlook-DEySeedy.js","/assets/worker-CP7Hfhmu.js","/fonts/barlow-500.woff2","/fonts/barlow-600.woff2","/fonts/barlow-700.woff2","/fonts/barlow-condensed-700.woff2","/fonts/inter-OFL.txt","/fonts/inter-ui.woff2","/fonts/licenses.txt","/fonts/noto-tc-ui.woff2","/fonts/notosanstc-OFL.txt","/fonts/righteous-400.woff2"];
const TIMEOUT = 5000;

self.addEventListener("install", (e) =>
  e.waitUntil(
    caches
      .open(SHELL)
      .then((c) => c.addAll(FILES.map((f) => new Request(f, { cache: "reload" })))),
  ),
);
// No skipWaiting: an open page keeps the shell it started with.
self.addEventListener("activate", (e) =>
  e.waitUntil(
    (async () => {
      for (const name of await caches.keys())
        if (name.startsWith("shell-") && name !== SHELL) await caches.delete(name);
      await self.clients.claim();
    })(),
  ),
);

const isManifest = (p) => /^\/data\/manifest-[a-z]+\.json$/.test(p);
const isHashed = (p) =>
  /^\/data\/.+\.[0-9a-f]{8}\.json$/.test(p) ||
  /^\/players\/.+-[0-9a-f]{10}\.webp$/.test(p);
// The same file across daily updates, whatever its content hash.
const stem = (p) => p.replace(/[.-][0-9a-f]{8,10}(\.\w+)$/, "$1");

async function put(path, res) {
  try {
    const cache = await caches.open(DATA);
    await cache.put(path, res);
    if (!isHashed(path)) return;
    for (const { url } of await cache.keys()) {
      const old = new URL(url).pathname;
      if (old !== path && stem(old) === stem(path)) await cache.delete(url);
    }
  } catch {} // storage full: the page still works online
}
async function previous(path) {
  const cache = await caches.open(DATA);
  for (const req of await cache.keys())
    if (stem(new URL(req.url).pathname) === stem(path)) return cache.match(req);
}
// Fresh when the network answers in time, otherwise the saved copy.
async function networkFirst(e, saved) {
  const network = fetch(e.request);
  const path = new URL(e.request.url).pathname;
  const stored = network
    .then((res) => (res.ok && isManifest(path) ? put(path, res.clone()) : undefined))
    .catch(() => {});
  e.waitUntil(stored);
  let timer;
  const late = new Promise((r) => (timer = setTimeout(r, TIMEOUT)));
  const res = await Promise.race([network.catch(() => {}), late]);
  clearTimeout(timer);
  return res || (await saved()) || network;
}
async function hashed(e, path) {
  const hit = await caches.match(path);
  if (hit) return hit;
  const res = await fetch(e.request).catch(() => {});
  if (res?.ok) {
    e.waitUntil(put(path, res.clone()));
    return res;
  }
  // Offline, or a saved manifest names a file the daily update has removed.
  return (await previous(path)) || res || Response.error();
}

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  const path = url.pathname;
  if (e.request.mode === "navigate")
    e.respondWith(networkFirst(e, () => caches.match("/")));
  else if (isManifest(path))
    e.respondWith(networkFirst(e, () => caches.match(path)));
  else if (isHashed(path)) e.respondWith(hashed(e, path));
  else if (FILES.includes(path))
    e.respondWith(caches.match(path).then((r) => r || fetch(e.request)));
});

self.addEventListener("message", (e) => {
  const keep = (e.data?.keep ?? [])
    .map((u) => new URL(u))
    .filter((u) => u.origin === location.origin)
    .map((u) => u.pathname)
    .filter((p) => isManifest(p) || isHashed(p));
  e.waitUntil(
    Promise.all(
      [...new Set(keep)].map(async (p) => {
        if (await caches.match(p)) return;
        const res = await fetch(p).catch(() => {});
        if (res?.ok) await put(p, res);
      }),
    ),
  );
});
