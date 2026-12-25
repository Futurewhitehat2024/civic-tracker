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

function resolvePath(urlPath) {
  let path = decodeURIComponent(urlPath.split("?")[0]);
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
  const port = 9333 + Math.floor(Math.random() * 200);
  const chrome = spawn(
    chromeBin,
    [
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--disable-dev-shm-usage",
      "--remote-debugging-address=127.0.0.1",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=/tmp/govwatcher-wave4-${port}`,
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
    const cspViolations = [];
    listeners.push((msg) => {
      if (msg.sessionId !== sessionId) return;
      if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") {
        consoleErrors.push(msg.params.args.map((arg) => arg.value || arg.description).join(" "));
      }
      if (msg.method === "Runtime.exceptionThrown") {
        consoleErrors.push(msg.params.exceptionDetails?.text || "exception");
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
        const details = res.result.exceptionDetails;
        throw new Error((details.exception && details.exception.description) || details.text || "evaluate failed");
      }
      return res.result?.result?.value;
    }
    const result = await run({ goto, evaluate, consoleErrors, cspViolations });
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
  await withChrome(async ({ goto, evaluate, consoleErrors }) => {
    const pages = [
      ["/", 1440, 900],
      ["/money/awards", 1440, 900],
      ["/place", 1440, 900],
      ["/search?q=Battelle", 1440, 900],
      ["/account", 1440, 900],
      ["/federal", 1440, 900],
      ["/bills/", 1440, 900],
      ["/", 390, 844],
      ["/money/awards", 390, 844],
      ["/place", 390, 844],
      ["/search?q=Battelle", 390, 844],
      ["/account", 390, 844],
      ["/federal", 390, 844],
      ["/bills/", 390, 844],
    ];
    for (const [path, width, height] of pages) {
      await goto(`${origin}${path}`, width, height);
      const metrics = await evaluate(`(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        title: document.title,
      }))()`);
      if (metrics.scrollWidth > metrics.clientWidth) {
        fail(`horizontal overflow on ${path} ${width}x${height}: ${JSON.stringify(metrics)}`);
      }
    }

    await goto(`${origin}/money/awards`, 1440, 900);
    await sleep(600);
    const awards = await evaluate(`(() => {
      const table = document.querySelector(".awards-table, .money-table");
      const filters = document.querySelector("#filters");
      const firstRow = table && table.querySelector("tbody tr");
      const header = document.querySelector(".site-header");
      const sortBtn = table && table.querySelector('button.sort[data-sort="title"]');
      const amountHeader = table && table.querySelector('th[aria-sort]');
      return {
        filterCols: filters ? getComputedStyle(filters).gridTemplateColumns.split(" ").length : 0,
        tableTop: table ? table.getBoundingClientRect().top : 9999,
        rowTop: firstRow ? firstRow.getBoundingClientRect().top : 9999,
        headerCount: table ? table.querySelectorAll("thead th").length : 0,
        sortButtons: table ? table.querySelectorAll("button.sort").length : 0,
        ariaSort: amountHeader ? amountHeader.getAttribute("aria-sort") : "",
        pills: document.querySelectorAll(".sam-pill").length,
        updated: document.querySelector("#updated")?.textContent || "",
        numeric: firstRow ? getComputedStyle(firstRow.querySelector(".num") || firstRow).fontVariantNumeric : "",
        exports: [...document.querySelectorAll(".export-strip a")].map((a) => a.textContent.trim()),
        sortReady: Boolean(sortBtn),
      };
    })()`);
    if (awards.filterCols < 3) fail(`award filters not 3 columns: ${JSON.stringify(awards)}`);
    if (awards.tableTop > 900 || awards.rowTop > 900) fail(`awards table below the fold: ${JSON.stringify(awards)}`);
    if (awards.sortButtons < 5 || !awards.sortReady) fail(`award sort headers missing: ${JSON.stringify(awards)}`);
    if (!/ET/.test(awards.updated)) fail(`awards freshness missing ET: ${awards.updated}`);
    if (awards.pills < 3) fail(`SAM.gov pills missing: ${JSON.stringify(awards)}`);
    for (const label of ["Export CSV", "Export JSON", "USAspending.gov", "SAM.gov"]) {
      if (!awards.exports.includes(label)) fail(`missing export ${label}`);
    }
    await evaluate(`document.querySelector('button.sort[data-sort="title"]').click()`);
    await sleep(200);
    const sorted = await evaluate(`document.querySelector('th[aria-sort="ascending"], th[aria-sort="descending"]')?.getAttribute("aria-sort") || ""`);
    if (!sorted) fail("clicking Recipient did not set aria-sort");

    await goto(`${origin}/place`, 1440, 900);
    await sleep(400);
    const place = await evaluate(`(() => ({
      paths: document.querySelectorAll(".place-map .flmap path[data-c]").length,
      live: document.querySelectorAll(".place-map .flmap path.live").length,
      legend: document.body.innerText.includes("live-meeting counties") && document.body.innerText.includes("statewide-only counties"),
      liveBadges: document.querySelectorAll(".badge-live").length,
      listed: document.querySelectorAll("#listed-counties .county-card").length,
    }))()`);
    if (place.paths !== 67 || place.live + place.listed !== 67 || !place.legend) fail(`place map incomplete: ${JSON.stringify(place)}`);
    if (place.liveBadges < place.live || place.listed < 1) fail(`county directories incomplete: ${JSON.stringify(place)}`);
    for (const query of ["Collier", "Naples", "34102", "34112", "34119", "Miami", "Tampa", "Orlando", "Jacksonville", "Tallahassee", "Fort Lauderdale", "Sarasota", "Fort Myers"]) {
      await evaluate(`(() => { const input = document.querySelector("#county-q"); input.value = ${JSON.stringify(query)}; input.dispatchEvent(new Event("input")); })()`);
      await sleep(80);
      const match = await evaluate(`document.querySelector("#county-match")?.textContent || ""`);
      const visible = await evaluate(`document.querySelectorAll("#live-counties .county-card:not([hidden]), #listed-counties .county-card:not([hidden])").length`);
      if (!/Matched /.test(match) && visible < 1) fail(`lookup failed for ${query}: ${match} visible=${visible}`);
    }

    await goto(`${origin}/`, 390, 844);
    await sleep(800);
    const ticker = await evaluate(`(() => {
      const items = [...document.querySelectorAll("#tickrow .tick")];
      const hrefs = items.map((a) => a.getAttribute("href"));
      const titles = items.map((a) => (a.querySelector("b")?.textContent || "").trim());
      const first = items[0];
      const headline = first && first.querySelector("b");
      const rect = headline ? headline.getBoundingClientRect() : null;
      return {
        count: items.length,
        uniqueHref: new Set(hrefs).size,
        uniqueTitle: new Set(titles).size,
        headline: headline ? headline.textContent.trim() : "",
        headlineVisible: Boolean(rect && rect.width > 80 && rect.left < 390 && rect.right > 40),
        health: document.querySelector("[data-utility-health]")?.textContent || "",
        themeIcons: document.querySelectorAll("#theme-toggle svg").length,
        themeLabel: document.querySelector("#theme-toggle")?.getAttribute("aria-label") || "",
      };
    })()`);
    if (ticker.count < 1) fail(`ticker empty: ${JSON.stringify(ticker)}`);
    if (ticker.uniqueHref !== ticker.count || ticker.uniqueTitle !== ticker.count) fail(`ticker duplicates: ${JSON.stringify(ticker)}`);
    if (!ticker.headline || !ticker.headlineVisible) fail(`390px ticker headline hidden: ${JSON.stringify(ticker)}`);
    if (ticker.themeIcons !== 1) fail(`theme toggle is not a single icon: ${JSON.stringify(ticker)}`);
    if (!/Switch to dark theme/.test(ticker.themeLabel)) fail(`theme aria-label: ${ticker.themeLabel}`);

    await goto(`${origin}/`, 1440, 900);
    await sleep(700);
    const home = await evaluate(`(() => {
      const trust = document.querySelector(".kpis");
      const items = [...(trust ? trust.querySelectorAll(".kpi") : [])];
      const tops = items.map((el) => Math.round(el.getBoundingClientRect().top));
      return {
        health: document.querySelector("[data-utility-health]")?.textContent || "",
        sameRow: tops.length === 4 && tops.every((top) => top === tops[0]),
        text: trust ? trust.innerText : "",
        themeIcons: document.querySelectorAll("#theme-toggle svg").length,
      };
    })()`);
    if (!/ET/.test(home.health)) fail(`status bar missing ET: ${home.health}`);
    if (!home.sameRow) fail(`homepage stat strip wrapped: ${JSON.stringify(home)}`);
    if (home.themeIcons !== 1) fail("desktop theme toggle is not a single icon");

    await goto(`${origin}/account`, 1440, 900);
    const account = await evaluate(`(() => {
      const layout = document.querySelector(".account-layout");
      const cols = layout ? getComputedStyle(layout).gridTemplateColumns.split(" ").length : 0;
      const main = document.querySelector("main")?.innerText || "";
      return { cols, unlocks: /What a free account unlocks/.test(main), start: /Start monitoring/.test(main) };
    })()`);
    if (account.cols < 2 || !account.unlocks || account.start) fail(`account layout: ${JSON.stringify(account)}`);

    if (consoleErrors.length) fail(`console errors: ${consoleErrors.join(" | ")}`);
  });
} finally {
  server.close();
}

if (!process.exitCode) {
  console.log("wave5 browser checks passed");
}
