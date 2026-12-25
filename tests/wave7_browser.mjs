import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { fileURLToPath } from "node:url";

const root = join(fileURLToPath(new URL(".", import.meta.url)), "..");
const docs = join(root, "docs");
const chromeBin = process.env.CHROME_BIN || "google-chrome";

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

const ALIASES = {
  "/contracts": "/money/awards.html",
  "/contracts/": "/money/awards.html",
  "/rules": "/federal.html",
  "/rules/": "/federal.html",
  "/legislation": "/bills/index.html",
  "/legislation/": "/bills/index.html",
};

function resolvePath(urlPath) {
  let path = decodeURIComponent(urlPath.split("?")[0]);
  if (ALIASES[path]) path = ALIASES[path];
  const fl = path.match(/^\/place\/fl\/([^/]+?)(?:\.html)?$/);
  if (fl) {
    return { redirect: `/place/${fl[1]}` };
  }
  if (path.endsWith("/")) path += "index.html";
  const candidates = [path];
  if (!extname(path)) {
    candidates.push(path + ".html", path + "/index.html");
  }
  return { candidates };
}

async function startServer() {
  const server = createServer(async (req, res) => {
    try {
      const url = new URL(req.url || "/", "http://127.0.0.1");
      const resolved = resolvePath(url.pathname);
      if (resolved.redirect) {
        res.writeHead(301, { location: resolved.redirect });
        res.end();
        return;
      }
      for (const candidate of resolved.candidates) {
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
  const port = 9533 + Math.floor(Math.random() * 200);
  const chrome = spawn(
    chromeBin,
    [
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--disable-dev-shm-usage",
      "--remote-debugging-address=127.0.0.1",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=/tmp/govwatcher-wave7-${port}`,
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
    await send("Log.enable", {}, sessionId);
    const consoleErrors = [];
    const cspViolations = [];
    listeners.push((msg) => {
      if (msg.sessionId !== sessionId) return;
      if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") {
        consoleErrors.push(msg.params.args.map((arg) => arg.value || arg.description).join(" "));
      }
      if (msg.method === "Runtime.exceptionThrown") {
        consoleErrors.push(msg.params.exceptionDetails?.text || "exception");
      }
      if (msg.method === "Log.entryAdded") {
        const text = String(msg.params?.entry?.text || "");
        if (/content security policy|csp/i.test(text)) {
          cspViolations.push(text);
        }
      }
    });
    async function goto(url, width, height) {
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
      await sleep(700);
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
    const result = await run({ goto, evaluate, consoleErrors, cspViolations, send, sessionId });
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
  await withChrome(async ({ goto, evaluate, consoleErrors, cspViolations }) => {
    const pages = [
      ["/", 1440, 900],
      ["/money/awards", 1440, 900],
      ["/place", 1440, 900],
      ["/place/collier", 1440, 900],
      ["/contracts", 1440, 900],
      ["/rules", 1440, 900],
      ["/legislation", 1440, 900],
      ["/search?q=Battelle", 1440, 900],
      ["/", 390, 844],
      ["/money/awards", 390, 844],
      ["/place", 390, 844],
      ["/place/collier", 390, 844],
      ["/contracts", 390, 844],
      ["/rules", 390, 844],
      ["/legislation", 390, 844],
      ["/search?q=Battelle", 390, 844],
    ];
    for (const [path, width, height] of pages) {
      await goto(`${origin}${path}`, width, height);
      const metrics = await evaluate(`(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        title: document.title,
        iso: /\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}/.test(document.body.innerText),
      }))()`);
      if (metrics.scrollWidth > metrics.clientWidth) {
        fail(`horizontal overflow on ${path} ${width}x${height}: ${JSON.stringify(metrics)}`);
      }
      if (metrics.iso) {
        fail(`raw ISO timestamp visible on ${path} ${width}x${height}`);
      }
    }

    await goto(`${origin}/place/collier`, 1440, 900);
    const county = await evaluate(`(() => ({
      crumbs: document.querySelector(".crumbs")?.innerText || "",
      updated: document.body.innerText,
      portal: Boolean(document.querySelector('a[href*="civicclerk"]')),
      nearby: /Nearby Florida counties/.test(document.body.innerText),
    }))()`);
    if (!/Briefing/.test(county.crumbs) || !/Florida Counties/.test(county.crumbs) || !/Collier County/.test(county.crumbs)) {
      fail(`county breadcrumb: ${JSON.stringify(county)}`);
    }
    if (!/updated/i.test(county.updated) || !/ ET/.test(county.updated) || !county.portal || !county.nearby) {
      fail(`county briefing layout: ${JSON.stringify(county)}`);
    }

    await goto(`${origin}/place`, 1440, 900);
    await evaluate(`document.querySelector('.place-map .flmap path[data-c="Collier"]').dispatchEvent(new MouseEvent("mouseenter", { bubbles: true }))`);
    await sleep(80);
    const preview = await evaluate(`(() => ({
      name: document.querySelector("#county-summary-name")?.textContent || "",
      open: document.querySelector("#county-summary-open")?.textContent || "",
    }))()`);
    if (!/Collier County/.test(preview.name) || !/Open (county|Collier) briefing/.test(preview.open)) {
      fail(`map preview: ${JSON.stringify(preview)}`);
    }

    await goto(`${origin}/money/awards`, 390, 844);
    await sleep(500);
    const awards = await evaluate(`(() => {
      const table = document.querySelector(".awards-table");
      const row = document.querySelector(".awards-table tbody tr");
      return {
        overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
        display: row ? getComputedStyle(row).display : "",
        verified: Boolean(document.querySelector(".sam-verified, .sam-missing")),
        summary: document.querySelector("#award-summary")?.textContent || "",
      };
    })()`);
    if (awards.overflow || awards.display !== "block" || !awards.verified || !/Showing/.test(awards.summary)) {
      fail(`awards mobile layout: ${JSON.stringify(awards)}`);
    }

    await goto(`${origin}/search?q=Battelle`, 1440, 900);
    await sleep(700);
    const search = await evaluate(`(() => ({
      cards: document.querySelectorAll(".result-card").length,
      badges: document.querySelectorAll(".result-card .src").length,
      summary: document.querySelector("#search-summary")?.innerText || "",
    }))()`);
    if (search.cards < 1 || search.badges < 1 || !/Showing/.test(search.summary)) {
      fail(`search results: ${JSON.stringify(search)}`);
    }

    if (consoleErrors.length) fail(`console errors: ${consoleErrors.join(" | ")}`);
    if (cspViolations.length) fail(`CSP violations: ${cspViolations.join(" | ")}`);
  });
} finally {
  server.close();
}

if (!process.exitCode) {
  console.log("wave7 browser checks passed");
}
