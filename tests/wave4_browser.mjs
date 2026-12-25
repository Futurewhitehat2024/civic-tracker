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
        throw new Error(res.result.exceptionDetails.text || "evaluate failed");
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
    await goto(`${origin}/`, 390, 844);
    const mobile = await evaluate(`(() => {
      const menu = document.querySelector(".menu-btn");
      const header = document.querySelector(".site-header");
      const utility = document.querySelector(".utility");
      const controls = [...document.querySelectorAll(".site-header .icon-btn, .site-header .site-name, .site-header .btn")];
      const visible = controls.filter((el) => {
        const style = getComputedStyle(el);
        return style.display !== "none" && style.visibility !== "hidden" && el.getClientRects().length;
      });
      return {
        menuRight: menu ? menu.getBoundingClientRect().right : null,
        menuVisible: menu ? getComputedStyle(menu).display !== "none" : false,
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        headerRight: header ? header.getBoundingClientRect().right : null,
        utilityScroll: utility ? utility.scrollWidth : null,
        utilityClient: utility ? utility.clientWidth : null,
        clipped: visible.filter((el) => el.getBoundingClientRect().right > 390.5).map((el) => el.className),
        searchButtons: [...document.querySelectorAll(".header-search")].filter((el) => getComputedStyle(el).display !== "none").length,
      };
    })()`);
    if (!(mobile.menuVisible && mobile.menuRight <= 390)) fail(`menu clipped: ${JSON.stringify(mobile)}`);
    if (mobile.scrollWidth > 390) fail(`horizontal overflow: ${JSON.stringify(mobile)}`);
    if (mobile.clipped.length) fail(`clipped header controls: ${JSON.stringify(mobile)}`);
    if (mobile.utilityScroll > mobile.utilityClient + 1) fail(`utility overflow: ${JSON.stringify(mobile)}`);

    await evaluate(`document.querySelector(".menu-btn").click()`);
    await sleep(150);
    const drawer = await evaluate(`(() => {
      const header = document.querySelector(".site-header");
      const menu = document.querySelector(".menu-btn");
      const labels = [...document.querySelectorAll('.site-header nav a, .site-header .drawer-actions a, .site-header .mast-account, .site-header .btn-primary')]
        .filter((el) => getComputedStyle(el).display !== "none" && el.getClientRects().length)
        .map((el) => el.textContent.trim());
      return {
        expanded: menu.getAttribute("aria-expanded"),
        open: header.classList.contains("nav-open"),
        labels,
      };
    })()`);
    if (drawer.expanded !== "true" || !drawer.open) fail(`menu did not open: ${JSON.stringify(drawer)}`);
    for (const label of ["Briefing", "Contracts & Awards", "Rulemaking", "Legislation", "Florida Counties", "Coverage", "Search", "Account", "Start monitoring"]) {
      if (!drawer.labels.includes(label)) fail(`drawer missing ${label}: ${JSON.stringify(drawer)}`);
    }

    const routes = [
      ["/", "Briefing"],
      ["/money/awards", "Contracts & Awards"],
      ["/federal", "Rulemaking"],
      ["/bills/", "Legislation"],
      ["/place", "Florida Counties"],
      ["/place/", "Florida Counties"],
      ["/coverage", "Coverage"],
      ["/search", "Search"],
      ["/search/", "Search"],
      ["/plans", "Plans"],
      ["/account", null],
    ];
    for (const [path, expected] of routes) {
      await goto(`${origin}${path}`, 1280, 800);
      const current = await evaluate(`([...document.querySelectorAll('nav[aria-label="Primary"] a[aria-current="page"]')].map((a) => a.textContent.trim()))`);
      if (expected) {
        if (current.length !== 1 || current[0] !== expected) fail(`${path} active nav ${JSON.stringify(current)} expected ${expected}`);
      } else if (current.length !== 0) {
        fail(`${path} should have no primary nav underline, got ${JSON.stringify(current)}`);
      }
    }

    await goto(`${origin}/`, 1440, 900);
    const desktop = await evaluate(`(() => {
      const header = document.querySelector(".site-header");
      const search = document.querySelector(".header-search");
      const navSearch = [...document.querySelectorAll('nav[aria-label="Primary"] a')].some((a) => a.textContent.trim() === "Search");
      return {
        headerHeight: header.getBoundingClientRect().height,
        searchDisplay: search ? getComputedStyle(search).display : "missing",
        navSearch,
        wrap: getComputedStyle(header).flexWrap,
      };
    })()`);
    if (desktop.headerHeight > 80) fail(`header wrapped at 1440: ${JSON.stringify(desktop)}`);
    if (desktop.searchDisplay !== "none") fail(`desktop still shows duplicate search icon: ${JSON.stringify(desktop)}`);
    if (!desktop.navSearch) fail("desktop nav is missing Search");

    await goto(`${origin}/`, 1280, 800);
    const mid = await evaluate(`document.querySelector(".site-header").getBoundingClientRect().height`);
    if (mid > 80) fail(`header wrapped at 1280: ${mid}`);

    await goto(`${origin}/search?q=battelle`, 1440, 900);
    await sleep(500);
    const search = await evaluate(`(() => {
      const text = document.body.innerText;
      const cards = document.querySelectorAll(".result-card, .search-card");
      return {
        text,
        cards: cards.length,
        asOf: document.querySelector("#as-of")?.textContent || "",
        hasToolbar: Boolean(document.querySelector(".search-toolbar")),
        chips: document.querySelectorAll(".search-toolbar [data-source], .search-chip").length,
      };
    })()`);
    if (/usa-award-CONT_AWD_/.test(search.text)) fail("search still shows raw award ids");
    if (/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(search.text)) fail("search still shows raw ISO timestamps");
    if (!/Updated\s+\w{3}\s+\d{1,2},\s+\d{4}/.test(search.asOf) || !/ET/.test(search.asOf)) {
      fail(`as-of line is not Eastern Time: ${search.asOf}`);
    }
    if (search.cards < 1) fail("search did not render result cards");
    if (!search.hasToolbar || search.chips < 3) fail(`search toolbar/chips missing: ${JSON.stringify({ toolbar: search.hasToolbar, chips: search.chips })}`);
    if (!/Official source/.test(search.text)) fail("search cards missing Official source");

    await goto(`${origin}/account`, 1440, 900);
    const account = await evaluate(`(() => {
      const box = document.querySelector("#age-confirm") || document.querySelector("#hosted-age");
      const label = box && box.closest("label");
      const rect = box.getBoundingClientRect();
      const style = getComputedStyle(label);
      return {
        width: rect.width,
        height: rect.height,
        gap: style.gap,
        display: style.display,
        text: label.innerText,
      };
    })()`);
    if (Math.abs(account.width - 18) > 2 || Math.abs(account.height - 18) > 2) {
      fail(`checkbox is not 18x18: ${JSON.stringify(account)}`);
    }
    if (!/18 or older/.test(account.text)) fail("age label missing");

    if (consoleErrors.length) fail(`console errors: ${consoleErrors.join(" | ")}`);
  });
} finally {
  server.close();
}

if (!process.exitCode) {
  console.log("wave4 browser checks passed");
}
