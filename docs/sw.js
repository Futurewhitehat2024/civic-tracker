var CACHE = "records-shell-v1";
var SHELL = [
  "index.html",
  "offline.html",
  "css/site.css",
  "css/tokens.css",
  "css/base.css",
  "css/chrome.css",
  "css/components.css",
  "css/fonts/newsreader-latin-opsz-normal.woff2",
  "css/fonts/source-sans-3-latin-wght-normal.woff2",
  "js/config.js",
  "js/common.js",
  "js/pwa.js",
  "manifest.webmanifest",
  "favicon.svg",
  "icons/icon-192.png",
  "icons/icon-512.png",
];

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(CACHE).then(function (cache) {
      return cache.addAll(SHELL.map(function (path) {
        return new URL(path, self.registration.scope).href;
      }));
    })
  );
  self.skipWaiting();
});

self.addEventListener("activate", function (event) {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", function (event) {
  if (event.request.method !== "GET") {
    return;
  }
  event.respondWith(route(event.request));
});

function route(request) {
  return fetch(request).then(function (response) {
    if (response.ok) {
      var copy = response.clone();
      caches.open(CACHE).then(function (cache) {
        if (isRecord(request.url)) {
          cache.put(request, copy.clone());
          remember(cache, request.url, copy);
        } else if (isShell(request.url)) {
          cache.put(request, copy);
        }
      });
    }
    return response;
  }).catch(function () {
    return caches.match(request).then(function (cached) {
      if (cached) {
        return cached;
      }
      if (request.mode === "navigate") {
        return caches.match(new URL("offline.html", self.registration.scope).href);
      }
      return new Response("", { status: 504, statusText: "Offline" });
    });
  });
}

function isShell(url) {
  return SHELL.some(function (path) {
    return url.indexOf(path) !== -1;
  });
}

function isRecord(url) {
  return /\/r\/(?:bill|vote|executive_order|federal_register|official)\/[^/]+\.html(?:$|\?)/.test(url);
}

function remember(cache, url, response) {
  response.text().then(function (html) {
    var match = /<title>([^<]*)<\/title>/.exec(html);
    var title = match ? decode(match[1]) : url;
    cache.match("last-viewed.json").then(function (existing) {
      var read = existing ? existing.json() : Promise.resolve([]);
      read.then(function (list) {
        var next = [{ url: url, title: title }].concat(
          (list || []).filter(function (item) {
            return item.url !== url;
          })
        ).slice(0, 20);
        cache.put(
          "last-viewed.json",
          new Response(JSON.stringify(next), {
            headers: { "Content-Type": "application/json" },
          })
        );
      });
    });
  });
}

function decode(value) {
  return value
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, "\"");
}
