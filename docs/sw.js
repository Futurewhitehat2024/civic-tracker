var CACHE = "records-shell-v2";
var SHELL = [
  "./",
  "index.html",
  "offline.html",
  "offline",
  "css/site.css",
  "css/tokens.css",
  "css/base.css",
  "css/chrome.css",
  "css/components.css",
  "css/visuals.css",
  "css/home.css",
  "css/fonts/newsreader-latin-opsz-normal.woff2",
  "css/fonts/source-sans-3-latin-wght-normal.woff2",
  "css/fonts/Inter-Regular.woff2",
  "r/record.css",
  "js/config.js",
  "js/common.js",
  "js/theme.js",
  "js/chrome.js",
  "js/home.js",
  "js/pwa.js",
  "js/offline.js",
  "js/flags.js",
  "js/intel-nav.js",
  "js/visuals.js",
  "manifest.webmanifest",
  "favicon.svg",
  "icons/icon-192.png",
  "icons/icon-512.png",
];

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(CACHE).then(function (cache) {
      return Promise.all(SHELL.map(function (path) {
        return precache(cache, path);
      }));
    })
  );
  self.skipWaiting();
});

self.addEventListener("activate", function (event) {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("message", function (event) {
  var url = event.data && event.data.url;
  if (!url || !isRecord(url)) {
    return;
  }
  event.waitUntil(
    fetch(url).then(function (response) {
      if (!response.ok) {
        return undefined;
      }
      return caches.open(CACHE).then(function (cache) {
        return saveRecord(cache, url, response);
      });
    }).catch(function () {
      return undefined;
    })
  );
});

self.addEventListener("fetch", function (event) {
  if (event.request.method !== "GET") {
    return;
  }
  event.respondWith(route(event));
});

function route(event) {
  var request = event.request;
  return fetch(request).then(function (response) {
    if (response.ok) {
      var copy = response.clone();
      event.waitUntil(
        caches.open(CACHE).then(function (cache) {
          if (isRecord(request.url)) {
            return saveRecord(cache, request.url, copy);
          }
          if (isShell(request.url)) {
            return cache.put(request, copy);
          }
          return undefined;
        })
      );
    }
    return response;
  }).catch(function () {
    return caches.match(request).then(function (cached) {
      if (cached) {
        return cached;
      }
      var alternate = isRecord(request.url) ? alternateRecordUrl(request.url) : "";
      if (alternate) {
        return caches.match(alternate).then(function (other) {
          if (other) {
            return other;
          }
          return offlineOrMiss(request);
        });
      }
      return offlineOrMiss(request);
    });
  });
}

function offlineOrMiss(request) {
  return Promise.resolve().then(function () {
      if (request.mode === "navigate") {
        return Response.redirect(new URL("offline.html", self.registration.scope).href, 302);
      }
      return new Response("", { status: 504, statusText: "Offline" });
  });
}

function precache(cache, path) {
  var url = new URL(path, self.registration.scope).href;
  return fetch(url).then(function (response) {
    if (!response.ok) {
      return undefined;
    }
    return response.arrayBuffer().then(function (body) {
      return cache.put(
        url,
        new Response(body, { status: 200, headers: response.headers })
      );
    });
  }).catch(function () {
    return undefined;
  });
}

function isShell(url) {
  return SHELL.some(function (path) {
    return url.indexOf(path) !== -1;
  });
}

function isRecord(url) {
  return /\/r\/(?:bill|vote|executive_order|federal_register|official)\/[^/?#]+(?:\.html)?(?:$|\?)/.test(url);
}

function saveRecord(cache, url, response) {
  var copy = response.clone();
  return cache.put(url, response).then(function () {
    var alternate = alternateRecordUrl(url);
    var stored = alternate ? cache.put(alternate, copy.clone()) : Promise.resolve();
    return stored.then(function () {
      return remember(cache, url, copy);
    });
  });
}

function alternateRecordUrl(url) {
  if (url.indexOf(".html") !== -1) {
    return url.replace(/\.html(?=$|\?)/, "");
  }
  return url.replace(/\/r\/(?:bill|vote|executive_order|federal_register|official)\/[^/?#]+/, function (path) {
    return path + ".html";
  });
}

function remember(cache, url, response) {
  return response.text().then(function (html) {
    var match = /<title>([^<]*)<\/title>/.exec(html);
    var title = match ? decode(match[1]) : url;
    return cache.match("last-viewed.json").then(function (existing) {
      var read = existing ? existing.json() : Promise.resolve([]);
      return read.then(function (list) {
        var next = [{ url: url, title: title }].concat(
          (list || []).filter(function (item) {
            return item.url !== url;
          })
        ).slice(0, 20);
        return cache.put(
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
