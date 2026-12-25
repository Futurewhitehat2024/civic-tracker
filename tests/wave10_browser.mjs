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
      if (url.pathname === "/api/auth") {
        res.writeHead(200, { "content-type": "application/json" });
        res.end(JSON.stringify({ configured: true }));
        return;
      }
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
  const port = 9933 + Math.floor(Math.random() * 200);
  const chrome = spawn(
    chromeBin,
    [
      "--headless=new",
      "--disable-gpu",
      "--no-sandbox",
      "--disable-dev-shm-usage",
      "--remote-debugging-address=127.0.0.1",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=/tmp/govwatcher-wave10-${port}`,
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
      await sleep(800);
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
      ["/account", 1440, 900],
      ["/place", 1440, 900],
      ["/coverage", 1440, 900],
      ["/money/spending", 1440, 900],
      ["/account", 390, 844],
      ["/place", 390, 844],
      ["/coverage", 390, 844],
      ["/money/spending", 390, 844],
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

    await goto(`${origin}/account`, 1440, 900);
    const account = await evaluate(`(() => {
      const hosted = document.querySelector("#hosted-account");
      const form = document.querySelector("#hosted-form") || document.querySelector("#account-form");
      const input = form && form.querySelector("input[type=email], input[type=text]");
      const actions = form && form.querySelector(".account-actions");
      const unlocks = document.querySelector(".account-unlocks");
      const left = document.querySelector(".account-card");
      const inputBox = input ? input.getBoundingClientRect() : null;
      const formBox = form ? form.getBoundingClientRect() : null;
      return {
        hostedVisible: hosted ? !hosted.hidden : false,
        cols: getComputedStyle(document.querySelector(".account-layout")).gridTemplateColumns.split(" ").length,
        inputWidth: inputBox ? Math.round(inputBox.width) : 0,
        formWidth: formBox ? Math.round(formBox.width) : 0,
        actions: actions ? actions.querySelectorAll(".btn").length : 0,
        glance: /Plans at a glance/i.test(unlocks ? unlocks.innerText : ""),
        alerts: /Get alerts/.test(unlocks ? unlocks.innerText : ""),
        compare: /Compare plans/.test(unlocks ? unlocks.innerText : ""),
        leftAlerts: /Get alerts/.test(left ? left.innerText : ""),
        leftHeight: left ? Math.round(left.getBoundingClientRect().height) : 0,
        rightHeight: unlocks ? Math.round(unlocks.getBoundingClientRect().height) : 0,
        payment: /This site does not collect payment. Every new account starts on Free./.test(document.body.innerText),
      };
    })()`);
    if (account.cols < 2 || !account.hostedVisible || account.actions < 2) {
      fail(`account layout: ${JSON.stringify(account)}`);
    }
    if (!account.formWidth || account.inputWidth < account.formWidth - 4) {
      fail(`account inputs are not full width: ${JSON.stringify(account)}`);
    }
    if (!account.glance || !account.alerts || !account.compare || account.leftAlerts || !account.payment) {
      fail(`account unlocks card: ${JSON.stringify(account)}`);
    }
    if (Math.abs(account.leftHeight - account.rightHeight) > 80) {
      fail(`account columns are unbalanced: ${JSON.stringify(account)}`);
    }

    await goto(`${origin}/place`, 1440, 900);
    const place = await evaluate(`(() => {
      const toolbar = document.querySelector(".place-export");
      const pills = toolbar ? [...toolbar.querySelectorAll(".btn")].map((el) => el.textContent.trim()) : [];
      const raw = /Meeting records:/.test(document.body.innerText);
      return {
        toolbar: Boolean(toolbar),
        radius: toolbar ? getComputedStyle(toolbar).borderRadius : "",
        pills,
        raw,
        note: toolbar ? toolbar.innerText : "",
      };
    })()`);
    if (!place.toolbar || place.raw || place.pills.join("|") !== "JSON|CSV|ICS calendar") {
      fail(`place export toolbar: ${JSON.stringify(place)}`);
    }
    if (!/Each meeting links to the official county portal/.test(place.note)) {
      fail(`place export note: ${JSON.stringify(place)}`);
    }

    await evaluate(`(() => {
      const collier = document.querySelector('.place-map .flmap path[data-c="Collier"]');
      collier.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    })()`);
    await sleep(200);
    const selected = await evaluate(`(() => {
      const open = document.querySelector("#county-summary-open");
      return {
        name: document.querySelector("#county-summary-name")?.textContent || "",
        badge: document.querySelector("#county-summary-badge")?.textContent || "",
        meetings: document.querySelector("#county-summary-meetings")?.textContent || "",
        href: open ? open.getAttribute("href") : "",
        label: open ? open.textContent.trim() : "",
        hidden: open ? open.hidden : true,
      };
    })()`);
    if (
      selected.name !== "Collier County" ||
      selected.badge !== "LIVE MEETING FEED" ||
      !/\d+ published meeting records/.test(selected.meetings) ||
      selected.href !== "collier.html" ||
      selected.label !== "Open Collier briefing" ||
      selected.hidden
    ) {
      fail(`selected county panel: ${JSON.stringify(selected)}`);
    }

    await evaluate(`(() => {
      const alachua = document.querySelector('.place-map .flmap path[data-c="Alachua"]');
      alachua.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    })()`);
    await sleep(200);
    const listed = await evaluate(`(() => ({
      badge: document.querySelector("#county-summary-badge")?.textContent || "",
      label: document.querySelector("#county-summary-open")?.textContent.trim() || "",
      href: document.querySelector("#county-summary-open")?.getAttribute("href") || "",
    }))()`);
    if (listed.badge !== "STATEWIDE COVERAGE" || listed.label !== "Open Alachua briefing" || listed.href !== "alachua.html") {
      fail(`listed county panel: ${JSON.stringify(listed)}`);
    }

    await goto(`${origin}/coverage`, 390, 844);
    const coverage = await evaluate(`(() => {
      const kpis = [...document.querySelectorAll(".kpi-strip > div")];
      const tops = kpis.map((el) => Math.round(el.getBoundingClientRect().top));
      const uniqueTops = [...new Set(tops)];
      const pills = document.querySelectorAll(".cross-links a").length;
      const table = document.querySelector(".coverage-table");
      return {
        kpiCount: kpis.length,
        rows: uniqueTops.length,
        pills,
        tableDisplay: table ? getComputedStyle(table.querySelector("tr")).display : "",
      };
    })()`);
    if (coverage.kpiCount !== 4 || coverage.rows !== 2 || coverage.pills !== 0) {
      fail(`coverage mobile briefing: ${JSON.stringify(coverage)}`);
    }

    await goto(`${origin}/money/spending`, 390, 844);
    await sleep(400);
    const spending = await evaluate(`(() => {
      const kpis = [...document.querySelectorAll(".kpi-strip > div")];
      const tops = kpis.map((el) => Math.round(el.getBoundingClientRect().top));
      const uniqueTops = [...new Set(tops)];
      const filters = document.querySelector(".filters");
      const checks = document.querySelector(".checks li");
      return {
        kpiCount: kpis.length,
        rows: uniqueTops.length,
        pills: document.querySelectorAll(".cross-links a").length,
        filterLeft: filters ? getComputedStyle(filters).borderLeftWidth : "",
        filterRight: filters ? getComputedStyle(filters).borderRightWidth : "",
        checkRadius: checks ? getComputedStyle(checks).borderRadius : "",
        months: document.querySelectorAll(".money-table tbody tr").length,
      };
    })()`);
    if (spending.kpiCount !== 4 || spending.rows !== 2 || spending.pills !== 0 || spending.months < 1) {
      fail(`spending mobile briefing: ${JSON.stringify(spending)}`);
    }
    if (Number.parseFloat(spending.filterLeft) > 1.5 || Number.parseFloat(spending.filterLeft) !== Number.parseFloat(spending.filterRight)) {
      fail(`spending filter rail: ${JSON.stringify(spending)}`);
    }

    await goto(`${origin}/coverage?theme=dark`, 1440, 900);
    const dark = await evaluate(`(() => {
      const kpi = document.querySelector(".kpi-strip strong");
      const lead = document.querySelector(".lead");
      return {
        theme: document.documentElement.getAttribute("data-theme"),
        kpi: kpi ? getComputedStyle(kpi).color : "",
        lead: lead ? getComputedStyle(lead).color : "",
        background: getComputedStyle(document.body).backgroundColor,
      };
    })()`);
    if (dark.theme !== "dark" || !dark.kpi || dark.kpi === dark.background) {
      fail(`coverage dark mode: ${JSON.stringify(dark)}`);
    }

    if (consoleErrors.length) fail(`console errors: ${consoleErrors.join(" | ")}`);
    if (cspViolations.length) fail(`CSP violations: ${cspViolations.join(" | ")}`);
  });
} finally {
  server.close();
}

if (!process.exitCode) {
  console.log("wave10 browser checks passed");
}
