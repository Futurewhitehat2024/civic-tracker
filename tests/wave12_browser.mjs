import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { fileURLToPath } from "node:url";

const root = join(fileURLToPath(new URL(".", import.meta.url)), "..");
const docs = join(root, "docs");
const chromeBin = process.env.CHROME_BIN || "google-chrome";
const artifacts = "/opt/cursor/artifacts";

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".xml": "application/rss+xml; charset=utf-8",
  ".ics": "text/calendar; charset=utf-8",
  ".csv": "text/csv; charset=utf-8",
  ".png": "image/png",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
  ".webmanifest": "application/manifest+json",
};

const REWRITES = {
  "/contracts": "/money/awards.html",
  "/contracts/": "/money/awards.html",
  "/rules": "/federal.html",
  "/rules/": "/federal.html",
  "/legislation": "/bills/index.html",
  "/legislation/": "/bills/index.html",
  "/place": "/place/index.html",
  "/search": "/search.html",
  "/account": "/account.html",
  "/coverage": "/coverage.html",
  "/status": "/status.html",
};

function resolvePath(urlPath) {
  let path = decodeURIComponent(urlPath.split("?")[0]);
  if (REWRITES[path]) path = REWRITES[path];
  if (path.endsWith("/")) path += "index.html";
  const candidates = [path];
  if (!extname(path)) {
    candidates.push(path + ".html", path + "/index.html");
  }
  return candidates;
}

async function startServer() {
  const server = createServer(async (req, res) => {
    try {
      const url = new URL(req.url || "/", "http://127.0.0.1");
      for (const candidate of resolvePath(url.pathname)) {
        const file = normalize(join(docs, candidate));
        if (!file.startsWith(docs)) continue;
        try {
          const body = await readFile(file);
          res.writeHead(200, { "content-type": MIME[extname(file)] || "application/octet-stream" });
          res.end(body);
          return;
        } catch {
          /* try next candidate */
        }
      }
      res.writeHead(404);
      res.end("not found");
    } catch (err) {
      res.writeHead(500);
      res.end(String(err));
    }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const { port } = server.address();
  return { server, origin: `http://127.0.0.1:${port}` };
}

async function waitFor(fn, tries = 150) {
  let lastErr = null;
  for (let i = 0; i < tries; i++) {
    try {
      const value = await fn();
      if (value) return value;
    } catch (err) {
      lastErr = err;
      if (String(err && err.message ? err.message : err).includes("chrome exited")) {
        throw err;
      }
    }
    await sleep(200);
  }
  throw lastErr || new Error("timed out");
}

async function withChrome(run) {
  const port = 9733 + Math.floor(Math.random() * 200);
  const chrome = spawn(
    chromeBin,
    [
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--disable-dev-shm-usage",
      "--remote-debugging-address=127.0.0.1",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=/tmp/govwatcher-wave12-${port}`,
      "about:blank",
    ],
    { stdio: ["ignore", "ignore", "pipe"] },
  );
  let chromeErr = "";
  chrome.stderr.on("data", (chunk) => {
    chromeErr += String(chunk);
  });
  try {
    const version = await waitFor(async () => {
      if (chrome.exitCode !== null) {
        throw new Error(`chrome exited ${chrome.exitCode}: ${chromeErr.slice(-500)}`);
      }
      const res = await fetch(`http://127.0.0.1:${port}/json/version`);
      return res.ok ? res.json() : null;
    });
    const ws = new WebSocket(version.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      ws.addEventListener("open", resolve);
      ws.addEventListener("error", reject);
    });
    let nextId = 0;
    const pending = new Map();
    const listeners = [];
    ws.addEventListener("message", (event) => {
      const msg = JSON.parse(event.data);
      if (msg.id && pending.has(msg.id)) {
        pending.get(msg.id)(msg);
        pending.delete(msg.id);
      }
      listeners.forEach((fn) => fn(msg));
    });
    function send(method, params = {}, sessionId) {
      const id = ++nextId;
      const payload = { id, method, params };
      if (sessionId) payload.sessionId = sessionId;
      ws.send(JSON.stringify(payload));
      return new Promise((resolve) => pending.set(id, resolve));
    }
    const created = await send("Target.createTarget", { url: "about:blank" });
    const attached = await send("Target.attachToTarget", {
      targetId: created.result.targetId,
      flatten: true,
    });
    const sessionId = attached.result.sessionId;
    await send("Page.enable", {}, sessionId);
    await send("Runtime.enable", {}, sessionId);
    await send("Network.enable", {}, sessionId);
    const consoleErrors = [];
    const requests = [];
    listeners.push((msg) => {
      if (msg.sessionId !== sessionId) return;
      if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") {
        consoleErrors.push(msg.params.args.map((arg) => arg.value || arg.description).join(" "));
      }
      if (msg.method === "Runtime.exceptionThrown") {
        consoleErrors.push(msg.params.exceptionDetails?.text || "exception");
      }
      if (msg.method === "Network.requestWillBeSent") {
        requests.push(msg.params.request.url);
      }
    });
    async function goto(url, width, height) {
      requests.length = 0;
      await send(
        "Emulation.setDeviceMetricsOverride",
        { width, height, deviceScaleFactor: 1, mobile: width < 768 },
        sessionId,
      );
      const loaded = new Promise((resolve) => {
        const onMsg = (msg) => {
          if (msg.sessionId === sessionId && msg.method === "Page.loadEventFired") {
            const idx = listeners.indexOf(onMsg);
            if (idx >= 0) listeners.splice(idx, 1);
            resolve();
          }
        };
        listeners.push(onMsg);
      });
      await send("Page.navigate", { url }, sessionId);
      await loaded;
      await sleep(900);
    }
    async function evaluate(expression) {
      const res = await send(
        "Runtime.evaluate",
        { expression, returnByValue: true, awaitPromise: true },
        sessionId,
      );
      if (res.result?.exceptionDetails) {
        throw new Error(res.result.exceptionDetails.text || "evaluate failed");
      }
      return res.result?.result?.value;
    }
    async function screenshot(name) {
      const shot = await send("Page.captureScreenshot", { format: "png" }, sessionId);
      await mkdir(artifacts, { recursive: true });
      await writeFile(join(artifacts, name), Buffer.from(shot.result.data, "base64"));
    }
    const result = await run({
      goto,
      evaluate,
      screenshot,
      consoleErrors,
      requests,
    });
    ws.close();
    return result;
  } catch (err) {
    const detail = err instanceof Error ? err.message : String(err);
    throw new Error(`${detail}${chromeErr ? `\n${chromeErr.slice(-800)}` : ""}`);
  } finally {
    chrome.kill("SIGKILL");
  }
}

function fail(message) {
  console.error(message);
  process.exitCode = 1;
}

const { server, origin } = await startServer();
try {
  await withChrome(async ({ goto, evaluate, screenshot, consoleErrors, requests }) => {
    const pages = [
      ["/", 1440, 900],
      ["/", 390, 844],
      ["/legislation", 1440, 900],
      ["/legislation", 390, 844],
      ["/contracts", 1440, 900],
      ["/contracts", 390, 844],
      ["/rules", 1440, 900],
      ["/rules", 390, 844],
      ["/place", 1440, 900],
      ["/place", 390, 844],
      ["/place/collier", 1440, 900],
      ["/place/collier", 390, 844],
      ["/search", 1440, 900],
      ["/search", 390, 844],
      ["/account", 1440, 900],
      ["/account", 390, 844],
      ["/coverage", 1440, 900],
      ["/coverage", 390, 844],
      ["/status", 1440, 900],
      ["/money/spending", 1440, 900],
      ["/money/spending", 390, 844],
    ];
    for (const [path, width, height] of pages) {
      const res = await fetch(`${origin}${path}`);
      if (res.status !== 200) fail(`HTTP ${res.status} on ${path}`);
      await goto(`${origin}${path}`, width, height);
      const metrics = await evaluate(`(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        title: document.title,
        loading: /JavaScript is required|Loading\\.\\.\\./i.test(document.body.innerText),
      }))()`);
      if (metrics.scrollWidth > metrics.clientWidth + 1) {
        fail(`horizontal overflow on ${path} ${width}x${height}: ${JSON.stringify(metrics)}`);
      }
      if (metrics.loading) fail(`incomplete initial state on ${path}`);
    }

    await goto(`${origin}/`, 1440, 900);
    const home = await evaluate(`(() => {
      const kpi = document.querySelector("#kpi-bills");
      const signals = document.querySelector("#lead-signals") || document.querySelector("#counties");
      const heroCtas = document.querySelectorAll(".hero .cta-row .btn").length;
      return {
        title: document.title,
        kpiTop: kpi ? Math.round(kpi.getBoundingClientRect().top) : 9999,
        signalsTop: signals ? Math.round(signals.getBoundingClientRect().top) : 9999,
        actionsTop: (() => {
          const node = document.querySelector("#counties");
          return node ? Math.round(node.getBoundingClientRect().top) : 9999;
        })(),
        heroCtas,
        trust: Boolean(document.querySelector(".trust")),
        chart: Boolean(document.querySelector("#chart svg")),
        caption: (document.querySelector("#chart-caption") || {}).textContent || "",
        legendPad: (() => {
          const card = document.querySelector(".brief");
          const legend = document.querySelector(".chart-legend");
          if (!card || !legend) return 0;
          return Math.round(card.getBoundingClientRect().bottom - legend.getBoundingClientRect().bottom);
        })(),
        tooltip: Boolean(document.querySelector("#chart-tooltip")),
      };
    })()`);
    if (!/GovWatcher/.test(home.title) || home.heroCtas) {
      fail(`home hero: ${JSON.stringify(home)}`);
    }
    if (home.trust) fail(`duplicate trust strip still present: ${JSON.stringify(home)}`);
    if (home.kpiTop > 900) fail(`KPI strip below fold: ${JSON.stringify(home)}`);
    if (home.signalsTop > 900) fail(`lead signals below fold: ${JSON.stringify(home)}`);
    if (!home.chart || !/official record date/.test(home.caption)) {
      fail(`activity chart: ${JSON.stringify(home)}`);
    }
    if (home.legendPad < 12) fail(`chart legend padding: ${JSON.stringify(home)}`);
    if (!home.tooltip) fail("chart tooltip missing");
    await screenshot("wave12-home-desktop.png");

    await goto(`${origin}/`, 390, 844);
    const mobileHome = await evaluate(`(() => ({
      trust: Boolean(document.querySelector(".trust")),
      chart: Boolean(document.querySelector("#chart svg")),
      kpiTop: Math.round((document.querySelector("#kpi-bills") || { getBoundingClientRect: () => ({ top: 9999 }) }).getBoundingClientRect().top),
    }))()`);
    if (mobileHome.trust || !mobileHome.chart) fail(`mobile home: ${JSON.stringify(mobileHome)}`);
    await screenshot("wave12-home-mobile.png");

    await goto(`${origin}/legislation`, 1440, 900);
    const bills = await evaluate(`(() => {
      const index = document.querySelector(".bill-index");
      const featured = document.querySelector(".bill-featured");
      return {
        title: document.title,
        featured: document.querySelectorAll("#results .briefing-card").length,
        index: document.querySelectorAll("#bill-index .bill-index-card").length,
        count: (document.querySelector("#bill-index-count") || {}).textContent || "",
        indexTop: index ? Math.round(index.getBoundingClientRect().top) : 9999,
        featuredTop: featured ? Math.round(featured.getBoundingClientRect().top) : 0,
        freshness: (document.querySelector("[data-freshness]") || {}).textContent || "",
      };
    })()`);
    if (bills.title !== "Legislation | GovWatcher" || bills.featured < 4 || bills.index < 25) {
      fail(`legislation index: ${JSON.stringify(bills)}`);
    }
    if (!/Showing 1–25 of/.test(bills.count)) fail(`bill count: ${bills.count}`);
    if (!(bills.indexTop < bills.featuredTop)) fail(`legislation order: ${JSON.stringify(bills)}`);
    if (!/Collector run/.test(bills.freshness) || !/ET/.test(bills.freshness)) {
      fail(`legislation freshness: ${bills.freshness}`);
    }
    await screenshot("wave12-legislation-desktop.png");

    await goto(`${origin}/legislation`, 390, 844);
    await screenshot("wave12-legislation-mobile.png");

    await goto(`${origin}/contracts`, 1440, 900);
    const awards = await evaluate(`(() => ({
      title: document.title,
      updated: (document.querySelector("#updated") || {}).textContent || "",
    }))()`);
    if (awards.title !== "Contracts & Awards | GovWatcher") fail(`awards title: ${awards.title}`);
    if (!/Collector run/.test(awards.updated) || !/USAspending snapshot/.test(awards.updated)) {
      fail(`awards freshness: ${awards.updated}`);
    }
    await screenshot("wave12-contracts-desktop.png");

    await goto(`${origin}/rules`, 1440, 900);
    const rules = await evaluate(`(() => ({
      title: document.title,
      cards: document.querySelectorAll("#feed .briefing-card, #prerender-feed .briefing-card").length,
    }))()`);
    if (rules.title !== "Federal Rulemaking | GovWatcher" || rules.cards < 1) {
      fail(`rules page: ${JSON.stringify(rules)}`);
    }
    if (requests.some((url) => url.includes("/data/federal.json"))) {
      fail("rules fetched the full federal archive on first paint");
    }
    await screenshot("wave12-rules-desktop.png");

    for (const path of ["/search", "/account", "/coverage", "/place", "/place/collier", "/money/spending"]) {
      await goto(`${origin}${path}`, 1440, 900);
      const chrome = await evaluate(`(() => ({
        title: document.title,
        crumbs: Boolean(document.querySelector(".crumbs")),
        header: Boolean(document.querySelector(".exec-header, .page-hero")),
        kpis: document.querySelectorAll(".kpi-strip > div").length,
      }))()`);
      if (!/\| GovWatcher$/.test(chrome.title) || !chrome.crumbs || chrome.kpis < 4) {
        fail(`page chrome ${path}: ${JSON.stringify(chrome)}`);
      }
    }

    if (consoleErrors.length) fail(`console errors: ${consoleErrors.join(" | ")}`);
  });
} finally {
  server.close();
}

if (!process.exitCode) {
  console.log("wave12 browser checks passed");
}
