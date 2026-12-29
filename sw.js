// Built by the plugin in vite.config.ts, which fills in the version and file list.
const SHELL = "shell-79d8ba843c";
const DATA = "data-v1";
const FILES = ["/","/trueovr.svg","/manifest.webmanifest","/assets/GamesPage-Bn6Pb_We.css","/assets/GamesPage-F422TVeY.js","/assets/GlobalSearchSheet-BidX6IYH.js","/assets/PlayerProfilePage-CWBTjmsg.css","/assets/PlayerProfilePage-Wlqmw-ww.js","/assets/PlayersPage-Ca6Cebmn.js","/assets/PlayersPage-D5IpyGtP.css","/assets/TeamHubPage-DKSNNSWE.js","/assets/TeamHubPage-DuHAxDOG.css","/assets/TeamsPage-Z8kIRqES.js","/assets/TradePage-BxJ3P8u0.css","/assets/TradePage-e3j1i42K.js","/assets/index-BzLfCD_e.css","/assets/index-T4XwUWeL.js","/assets/lists-vdVI9SZy.css","/assets/players-CfpgvuOW.js","/assets/players-DB5UPgZ4.css","/assets/react-YPNf33Uv.js","/assets/worker-CJxEG0jo.js","/fonts/barlow-500.woff2","/fonts/barlow-600.woff2","/fonts/barlow-700.woff2","/fonts/barlow-condensed-700.woff2","/fonts/inter-OFL.txt","/fonts/inter-ui.woff2","/fonts/licenses.txt","/fonts/noto-tc-ui.woff2","/fonts/notosanstc-OFL.txt","/fonts/righteous-400.woff2"];
const TIMEOUT = 5000;

self.addEventListener("install", (e) =>
  e.waitUntil(
    caches
      .open(SHELL)
      .then((c) => c.addAll(FILES.map((f) => new Request(f, {
        cache: f.startsWith("/assets/") ? "default" : "reload",
      })))),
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

const isManifest = (p) => /^\/data\/manifest-[a-z0-9-]+\.json$/.test(p);
const isHashed = (p) =>
  /^\/data\/.+\.[0-9a-f]{8}\.json$/.test(p) ||
  /^\/players\/.+-[0-9a-f]{10}\.webp$/.test(p);
// The same file across daily updates, whatever its content hash.
const stem = (p) => p.replace(/[.-][0-9a-f]{8,10}(\.\w+)$/, "$1");

// One scan per worker lifetime, shared by concurrent portrait/JSON requests.
let byStem;
function index(cache) {
  return byStem ??= cache.keys().then(keys => {
    const paths = new Map();
    for (const req of keys) {
      const path = new URL(req.url).pathname;
      if (isHashed(path)) paths.set(stem(path), path);
    }
    return paths;
  }).catch(err => {
    byStem = undefined;
    throw err;
  });
}
async function put(path, res) {
  try {
    const cache = await caches.open(DATA);
    const paths = isHashed(path) ? await index(cache) : null;
    await cache.put(path, res);
    if (!paths) return;
    const key = stem(path), old = paths.get(key);
    paths.set(key, path);
    if (old && old !== path) await cache.delete(old);
  } catch {} // storage full: the page still works online
}
async function previous(path) {
  const cache = await caches.open(DATA);
  const old = (await index(cache)).get(stem(path));
  if (old) return cache.match(old);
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
  if (e.request.mode === "navigate" && /^\/(?:(?:games|teams|players|trade|rank|stats)(?:\/[^.]*)?)?$/.test(path))
    // Keep the document and its JS in the same installed release. Registration
    // checks for a new worker while the current shell is already usable.
    e.respondWith(caches.match("/", { cacheName: SHELL }).then(r => r || fetch(e.request)));
  else if (e.request.mode === "navigate")
    e.respondWith(networkFirst(e, () => caches.match("/")));
  else if (isManifest(path))
    e.respondWith(networkFirst(e, () => caches.match(path)));
  else if (isHashed(path)) e.respondWith(hashed(e, path));
  else if (FILES.includes(path))
    e.respondWith(caches.match(path, { cacheName: SHELL }).then((r) => r || fetch(e.request)));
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
