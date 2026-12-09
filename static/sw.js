/*
 * Service Worker（讓網站可以「加到主畫面」、沒網路時顯示離線頁）
 *
 * 快取原則（保護個資）：
 *   - 只快取 /static/ 底下的公開檔案（CSS、JS、圖示）與離線頁
 *   - 網頁本身（含血壓紀錄、帳號資料）一律直接向伺服器要，不存在手機快取裡
 *   - 沒網路時，網頁請求改顯示離線頁
 */
const CACHE = "bp-helper-v3";   // 改了圖示或配色就加 1，手機會丟掉舊的快取
const OFFLINE_URL = "/offline/";

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(c => c.addAll([OFFLINE_URL, "/static/icons/icon-192.png"])));
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))));
  self.clients.claim();
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;                 // 表單送出等一律直接給伺服器
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  if (req.mode === "navigate") {                    // 網頁：先問伺服器，沒網路才顯示離線頁
    event.respondWith(fetch(req).catch(() => caches.match(OFFLINE_URL)));
    return;
  }
  if (url.pathname.startsWith("/static/")) {        // 公開檔案：有快取就用，沒有再下載並存起來
    event.respondWith(caches.match(req).then(hit => hit || fetch(req).then(resp => {
      if (resp.ok) { const copy = resp.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return resp;
    })));
  }
});
