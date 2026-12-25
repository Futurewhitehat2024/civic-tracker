(function () {
  var script = document.currentScript;
  var rootUrl = script ? new URL("../", script.src) : new URL("./", location.href);

  function asset(path) {
    return new URL(path, rootUrl).href;
  }

  function rel(path) {
    var here = location.pathname.replace(/\\/g, "/");
    var depth = 0;
    var docsAt = here.lastIndexOf("/docs/");
    var tail = docsAt === -1 ? here : here.slice(docsAt + 5);
    var parts = tail.split("/").filter(Boolean);
    if (parts.length && parts[parts.length - 1].indexOf(".") !== -1) {
      parts.pop();
    }
    depth = parts.length;
    var prefix = "";
    for (var i = 0; i < depth; i++) {
      prefix += "../";
    }
    return prefix + path;
  }

  function currentTheme() {
    return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  }

  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("gw-theme", theme);
    } catch (err) {
      /* Ignore blocked storage. */
    }
    var btn = document.getElementById("theme-toggle");
    if (!btn) {
      return;
    }
    var moonPath = '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z"/>';
    var sunPath =
      '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>';
    btn.innerHTML =
      '<svg class="theme-icon ' +
      (theme === "dark" ? "sun" : "moon") +
      '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">' +
      (theme === "dark" ? sunPath : moonPath) +
      "</svg>";
    btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    btn.setAttribute("aria-label", theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
  }

  function jurisdiction() {
    try {
      return localStorage.getItem("gw-jurisdiction") || "all";
    } catch (err) {
      return "all";
    }
  }

  function setJurisdiction(value) {
    try {
      localStorage.setItem("gw-jurisdiction", value);
    } catch (err) {
      /* Ignore blocked storage. */
    }
    document.documentElement.setAttribute("data-jurisdiction", value);
    document.dispatchEvent(new CustomEvent("gw:jurisdiction", { detail: value }));
  }

  function splitBrand(node) {
    var name = (window.CIVIC && CIVIC.name) || node.textContent || "";
    if (!name) {
      return;
    }
    var match = name.match(/^([A-Z][a-z]+)([A-Z].*)$/);
    node.replaceChildren();
    if (match) {
      node.appendChild(document.createTextNode(match[1]));
      var em = document.createElement("em");
      em.textContent = match[2];
      node.appendChild(em);
    } else {
      node.textContent = name;
    }
  }

  function themeButton() {
    var existing = document.getElementById("theme-toggle");
    if (existing) {
      existing.addEventListener("click", function () {
        setTheme(currentTheme() === "dark" ? "light" : "dark");
      });
      return existing;
    }
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "icon-btn";
    btn.id = "theme-toggle";
    btn.setAttribute("aria-label", "Switch to dark theme");
    btn.innerHTML =
      '<svg class="theme-icon moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z"/></svg>';
    btn.addEventListener("click", function () {
      setTheme(currentTheme() === "dark" ? "light" : "dark");
    });
    return btn;
  }

  function currentPath() {
    var path = location.pathname.replace(/\\/g, "/");
    if (path.length > 1 && path.endsWith("/")) {
      path = path.slice(0, -1);
    }
    return path;
  }

  function isBriefing(path) {
    return (
      path === "/" ||
      path === "/index.html" ||
      path.endsWith("/docs") ||
      path.endsWith("/docs/index.html")
    );
  }

  function inSection(path, folder) {
    return (
      path === "/" + folder ||
      path.endsWith("/" + folder) ||
      path.indexOf("/" + folder + "/") !== -1 ||
      path.endsWith("/" + folder + ".html")
    );
  }

  function navItems() {
    return [
      ["Briefing", "index.html"],
      ["Contracts & Awards", "money/awards.html"],
      ["Rulemaking", "federal.html"],
      ["Legislation", "bills/index.html"],
      ["Florida Counties", "place/index.html"],
      ["Coverage", "coverage.html"],
      ["Search", "search.html"],
    ];
  }

  function navGroups() {
    return [
      { label: "Briefing", href: "index.html" },
      {
        label: "Federal",
        items: [
          ["Rulemaking", "federal.html"],
          ["Legislation", "bills/index.html"],
          ["Contracts & Awards", "money/awards.html"],
          ["Federal Spending", "money/spending.html"],
        ],
      },
      {
        label: "Florida",
        items: [
          ["Florida Counties", "place/index.html"],
          ["Collier County", "place/collier.html"],
          ["Live Meeting Feeds", "place/index.html#live-counties"],
        ],
      },
      {
        label: "Coverage & Data",
        items: [
          ["Coverage", "coverage.html"],
          ["Exports & API", "widgets/feeds/index.html"],
          ["Plans", "plans.html"],
        ],
      },
      { label: "Search", href: "search.html" },
    ];
  }

  function linkIsCurrent(target, path) {
    var clean = String(target || "").split("#")[0];
    return (
      (clean === "index.html" && isBriefing(path)) ||
      (clean === "federal.html" && (path.endsWith("/federal") || path.endsWith("/federal.html") || path.endsWith("/rules") || path.indexOf("/r/federal_register/") !== -1)) ||
      (clean === "bills/index.html" && (inSection(path, "bills") || path.endsWith("/legislation") || path.indexOf("/r/bill/") !== -1 || path.indexOf("/r/vote/") !== -1)) ||
      (clean === "place/index.html" && inSection(path, "place") && path.indexOf("/place/collier") === -1) ||
      (clean === "place/collier.html" && (path.endsWith("/place/collier") || path.endsWith("/place/collier.html"))) ||
      (clean === "coverage.html" && (path.endsWith("/coverage") || path.endsWith("/coverage.html") || path.endsWith("/status") || path.endsWith("/status.html"))) ||
      (clean === "search.html" && (inSection(path, "search") || path.endsWith("/search.html"))) ||
      (clean === "money/awards.html" && (path.endsWith("/money/awards") || path.endsWith("/money/awards.html") || path.endsWith("/awards.html") || path.endsWith("/contracts") || path.endsWith("/contracts/"))) ||
      (clean === "money/spending.html" && (path.indexOf("/money/spending") !== -1 || path.endsWith("/money") || path.endsWith("/money/"))) ||
      (clean === "plans.html" && (path.endsWith("/plans") || path.endsWith("/plans.html"))) ||
      (clean === "widgets/feeds/index.html" && path.indexOf("/widgets/feeds") !== -1)
    );
  }

  function closeDrops(except) {
    document.querySelectorAll(".nav-drop").forEach(function (drop) {
      if (drop === except) {
        return;
      }
      drop.classList.remove("open");
      var btn = drop.querySelector(".nav-drop-btn");
      if (btn) {
        btn.setAttribute("aria-expanded", "false");
      }
    });
  }

  function bindDropdowns(nav) {
    nav.querySelectorAll(".nav-drop").forEach(function (drop) {
      var btn = drop.querySelector(".nav-drop-btn");
      if (!btn || btn.getAttribute("data-bound") === "1") {
        return;
      }
      btn.setAttribute("data-bound", "1");
      function setOpen(open) {
        drop.classList.toggle("open", open);
        btn.setAttribute("aria-expanded", open ? "true" : "false");
        if (open && window.matchMedia("(min-width: 768px)").matches) {
          closeDrops(drop);
        }
      }
      btn.addEventListener("click", function (event) {
        event.preventDefault();
        if (window.matchMedia("(min-width: 768px)").matches) {
          setOpen(true);
          return;
        }
        setOpen(!drop.classList.contains("open"));
      });
      btn.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
          setOpen(false);
          btn.focus();
        }
      });
      drop.addEventListener("mouseenter", function () {
        if (window.matchMedia("(min-width: 768px)").matches) {
          setOpen(true);
        }
      });
      drop.addEventListener("mouseleave", function () {
        if (window.matchMedia("(min-width: 768px)").matches) {
          setOpen(false);
        }
      });
    });
    if (!nav.getAttribute("data-drop-keys")) {
      nav.setAttribute("data-drop-keys", "1");
      document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
          closeDrops();
          document.querySelectorAll("details.export-menu[open]").forEach(function (menu) {
            menu.removeAttribute("open");
          });
        }
      });
      document.addEventListener("click", function (event) {
        if (!event.target.closest(".nav-drop") && !event.target.closest(".menu-btn")) {
          closeDrops();
        }
        if (!event.target.closest("details.export-menu")) {
          document.querySelectorAll("details.export-menu[open]").forEach(function (menu) {
            menu.removeAttribute("open");
          });
        }
      });
    }
  }

  function unifyNav(header) {
    var nav = header.querySelector('nav[aria-label="Primary"]');
    if (!nav) {
      nav = document.createElement("nav");
      nav.setAttribute("aria-label", "Primary");
      header.appendChild(nav);
    }
    var path = currentPath();
    nav.replaceChildren();
    navGroups().forEach(function (group) {
      if (!group.items) {
        var link = document.createElement("a");
        link.href = rel(group.href);
        link.textContent = group.label;
        if (linkIsCurrent(group.href, path)) {
          link.setAttribute("aria-current", "page");
        }
        nav.appendChild(link);
        return;
      }
      var drop = document.createElement("div");
      drop.className = "nav-drop";
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "nav-drop-btn";
      btn.setAttribute("aria-expanded", "false");
      btn.setAttribute("aria-haspopup", "true");
      btn.textContent = group.label;
      var menu = document.createElement("div");
      menu.className = "nav-drop-menu";
      var groupCurrent = false;
      group.items.forEach(function (pair) {
        var item = document.createElement("a");
        item.href = rel(pair[1]);
        item.textContent = pair[0];
        if (pair[0] !== "Live Meeting Feeds" && linkIsCurrent(pair[1], path)) {
          item.setAttribute("aria-current", "page");
          groupCurrent = true;
        }
        menu.appendChild(item);
      });
      if (groupCurrent) {
        btn.setAttribute("aria-current", "true");
      }
      drop.appendChild(btn);
      drop.appendChild(menu);
      nav.appendChild(drop);
    });
    bindDropdowns(nav);
  }

  function upgradeHeader() {
    var header = document.querySelector("header.site-header, header.masthead");
    if (!header) {
      header = document.createElement("header");
      header.className = "site-header wrap";
      var brand = document.createElement("a");
      brand.className = "site-name";
      brand.href = rel("index.html");
      brand.setAttribute("data-site-name", "");
      header.appendChild(brand);
      var skip = document.querySelector(".skip-link");
      if (skip && skip.parentNode) {
        skip.parentNode.insertBefore(header, skip.nextSibling);
      } else {
        document.body.insertBefore(header, document.body.firstChild);
      }
    }
    if (header.getAttribute("data-chrome") === "ready") {
      return;
    }
    header.setAttribute("data-chrome", "ready");
    unifyNav(header);
    var brand = header.querySelector("[data-site-name], .brand-name, .site-name");
    if (brand) {
      splitBrand(brand);
    }
    var actions = header.querySelector(".mast-actions");
    if (!actions) {
      actions = document.createElement("div");
      actions.className = "mast-actions";
      header.appendChild(actions);
    }
    if (!actions.querySelector(".header-search")) {
      var search = document.createElement("a");
      search.className = "icon-btn header-search";
      search.href = rel("search.html");
      search.setAttribute("aria-label", "Search public records");
      search.innerHTML =
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';
      actions.insertBefore(search, actions.firstChild);
    }
    if (!actions.querySelector(".mast-account")) {
      var account = document.createElement("a");
      account.className = "btn btn-ghost mast-account";
      account.href = rel("account.html");
      account.textContent = "Account";
      actions.appendChild(account);
    }
    if (!document.getElementById("theme-toggle")) {
      actions.appendChild(themeButton());
    } else {
      themeButton();
    }
    if (!actions.querySelector(".btn-primary")) {
      var start = document.createElement("a");
      start.className = "btn btn-primary mast-start";
      start.href = rel("watch.html");
      start.textContent = "Start monitoring";
      actions.appendChild(start);
    }
    var drawer = header.querySelector(".drawer-actions");
    if (!drawer) {
      drawer = document.createElement("div");
      drawer.className = "drawer-actions";
      var drawerAccount = document.createElement("a");
      drawerAccount.className = "btn btn-ghost";
      drawerAccount.href = rel("account.html");
      drawerAccount.textContent = "Account";
      var drawerStart = document.createElement("a");
      drawerStart.className = "btn btn-primary";
      drawerStart.href = rel("watch.html");
      drawerStart.textContent = "Start monitoring";
      drawer.appendChild(drawerAccount);
      drawer.appendChild(drawerStart);
      header.appendChild(drawer);
    }
    var menu = actions.querySelector(".menu-btn");
    if (!menu) {
      menu = document.createElement("button");
      menu.type = "button";
      menu.className = "icon-btn menu-btn";
      menu.setAttribute("aria-label", "Menu");
      menu.setAttribute("aria-expanded", "false");
      menu.innerHTML =
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>';
      actions.appendChild(menu);
    }
    menu.addEventListener("click", function () {
      var open = header.classList.toggle("nav-open");
      menu.setAttribute("aria-expanded", open ? "true" : "false");
      header.querySelectorAll(".nav-drop").forEach(function (drop) {
        drop.classList.toggle("open", open);
        var btn = drop.querySelector(".nav-drop-btn");
        if (btn) {
          btn.setAttribute("aria-expanded", open ? "true" : "false");
        }
      });
    });
    setTheme(currentTheme());
  }

  function utilityBar() {
    if (document.querySelector(".utility") || document.body.getAttribute("data-widget")) {
      return;
    }
    var bar = document.createElement("div");
    bar.className = "utility";
    bar.innerHTML =
      '<div class="utility-inner"><div class="l"><span class="mono" data-utility-date></span><span class="sep"></span><span class="utility-health"><span class="dot"></span><span data-utility-health>Collector status from the latest run</span></span></div><div class="r"><span class="hide-m">Jurisdiction</span><div class="seg" id="jur"><button type="button" data-j="all">Federal + Florida</button><button type="button" data-j="federal">Federal</button><button type="button" data-j="florida">Florida</button></div></div></div>';
    var header = document.querySelector("header.site-header, header.masthead");
    if (header && header.parentNode) {
      header.parentNode.insertBefore(bar, header);
    } else {
      document.body.insertBefore(bar, document.body.firstChild);
    }
    var now = new Date();
    var dateNode = bar.querySelector("[data-utility-date]");
    if (dateNode) {
      var wide = window.matchMedia("(min-width: 768px)").matches;
      dateNode.textContent = now.toLocaleDateString("en-US", wide
        ? { weekday: "long", year: "numeric", month: "long", day: "numeric" }
        : { month: "short", day: "numeric" });
    }
    var selected = jurisdiction();
    document.documentElement.setAttribute("data-jurisdiction", selected);
    bar.querySelectorAll("#jur button").forEach(function (button) {
      if (button.getAttribute("data-j") === selected) {
        button.classList.add("on");
      }
      button.addEventListener("click", function () {
        bar.querySelectorAll("#jur button").forEach(function (other) {
          other.classList.remove("on");
        });
        button.classList.add("on");
        setJurisdiction(button.getAttribute("data-j") || "all");
      });
    });
    fetch(asset("data/status.json"), { cache: "no-cache" })
      .then(function (res) {
        return res.ok ? res.json() : null;
      })
      .then(function (feed) {
        var health = bar.querySelector("[data-utility-health]");
        if (!health || !feed) {
          return;
        }
        var items = Array.isArray(feed.items) ? feed.items : [];
        var bad = items.filter(function (item) {
          return item && ((item.errors && item.errors.length) || item.stale);
        });
        var stamp = feed.updated ? new Date(feed.updated) : null;
        var when =
          stamp && !Number.isNaN(stamp.getTime())
            ? stamp.toLocaleString("en-US", {
                timeZone: "America/New_York",
                month: "short",
                day: "numeric",
                hour: "numeric",
                minute: "2-digit",
              }) + " ET"
            : "";
        if (bad.length) {
          health.textContent = bad.length + " collector" + (bad.length === 1 ? "" : "s") + " need attention";
        } else {
          var compact = !window.matchMedia("(min-width: 768px)").matches;
          health.textContent = compact
            ? "Collectors healthy" + (when ? " · " + when : "")
            : "All collectors healthy" + (when ? " · updated " + when : "");
        }
      })
      .catch(function () {
        var health = bar.querySelector("[data-utility-health]");
        if (health) {
          health.textContent = "Collector status unavailable";
        }
      });
  }

  function tickerKey(item) {
    if (window.CivicDedupe) {
      return CivicDedupe.key(item);
    }
    return String(item.identifier || item.id || item.url || item.title || "");
  }

  function shortTickerSource(item) {
    var source = String((item && item.source) || "");
    var kind = String((item && item.kind) || "");
    if (kind === "federal_register" || source.indexOf("Federal Register") !== -1) {
      return "FED REG";
    }
    if (kind === "bill" || kind === "vote" || source.indexOf("Congress") !== -1) {
      return "CONGRESS";
    }
    if (source.indexOf("USAspending") !== -1 || kind === "award" || kind === "grant") {
      return "USASPEND";
    }
    if (kind === "fl-bill" || source.indexOf("Florida Legislature") !== -1) {
      return "FL LEG";
    }
    if (kind === "meeting" || source.toLowerCase().indexOf("county") !== -1) {
      return "FL COUNTY";
    }
    return source || "RECORD";
  }

  function ticker() {
    if (document.querySelector(".ticker") || document.body.getAttribute("data-widget")) {
      return;
    }
    if (!document.body.classList.contains("home-briefing")) {
      return;
    }
    var host = document.createElement("div");
    host.className = "ticker";
    host.setAttribute("aria-label", "Live federal and Florida action strip");
    host.innerHTML =
      '<div class="ticker-inner"><div class="label"><span class="dot"></span> <span class="label-full">LIVE ACTIONS</span><span class="label-short">LIVE</span></div><div class="track"><div class="row" id="tickrow"></div></div></div>';
    var header = document.querySelector("header.site-header, header.masthead");
    if (header && header.parentNode) {
      header.parentNode.insertBefore(host, header.nextSibling);
    }
    fetch(asset("data/federal-recent.json"), { cache: "no-cache" })
      .then(function (res) {
        return res.ok ? res.json() : { items: [] };
      })
      .then(function (feed) {
        var items = Array.isArray(feed.items) ? feed.items.slice() : [];
        if (window.CivicDedupe) {
          items = CivicDedupe.unique(items);
        } else {
          var seen = {};
          items = items.filter(function (item) {
            var key = tickerKey(item);
            if (!key || seen[key]) {
              return false;
            }
            seen[key] = true;
            return true;
          });
        }
        var seenHref = {};
        var seenTitle = {};
        items = items.filter(function (item) {
          var href = String((item && (item.url || item.href || item.id)) || "")
            .trim()
            .toLowerCase();
          var title = String((item && item.title) || "")
            .trim()
            .toLowerCase();
          if ((href && seenHref[href]) || (title && seenTitle[title])) {
            return false;
          }
          if (href) {
            seenHref[href] = true;
          }
          if (title) {
            seenTitle[title] = true;
          }
          return Boolean(href || title);
        });
        items.sort(function (a, b) {
          return String(b.date || "").localeCompare(String(a.date || ""));
        });
        var row = host.querySelector("#tickrow");
        if (!row) {
          return;
        }
        row.replaceChildren();
        items.slice(0, 12).forEach(function (item) {
          var srcClass = item.kind === "federal_register" ? "fr" : item.jurisdiction && item.jurisdiction.level === "state" ? "fl" : "";
          var link = document.createElement("a");
          link.className = "tick";
          link.href = rel("r/" + item.kind + "/" + item.id + ".html");
          var time = document.createElement("time");
          time.textContent = item.date || "";
          var src = document.createElement("span");
          src.className = "src " + srcClass;
          var srcFull = document.createElement("span");
          srcFull.className = "src-full";
          srcFull.textContent = item.source || "Record";
          var srcShort = document.createElement("span");
          srcShort.className = "src-short";
          srcShort.textContent = shortTickerSource(item);
          src.appendChild(srcFull);
          src.appendChild(srcShort);
          var title = document.createElement("b");
          title.textContent = item.title || "Record";
          title.setAttribute("title", item.title || "Record");
          link.appendChild(time);
          link.appendChild(src);
          link.appendChild(title);
          row.appendChild(link);
        });
      })
      .catch(function () {
        var row = host.querySelector("#tickrow");
        if (row) {
          row.textContent = "Live actions appear when the federal feed is published.";
        }
      });
  }

  function polishFooter() {
    var nav = document.querySelector('nav[aria-label="Legal"]');
    if (!nav) {
      return;
    }
    var order = ["Disclaimer", "Privacy", "Terms"];
    var links = Array.prototype.slice.call(nav.querySelectorAll("a"));
    order.reverse().forEach(function (label) {
      var match = links.filter(function (link) {
        return link.textContent.trim() === label;
      })[0];
      if (match) {
        nav.insertBefore(match, nav.firstChild);
      }
    });
  }

  function ensureFavicon() {
    if (document.querySelector('link[rel="icon"][href$="favicon.ico"]')) {
      return;
    }
    var icon = document.createElement("link");
    icon.rel = "icon";
    icon.href = rel("favicon.ico");
    icon.type = "image/x-icon";
    document.head.appendChild(icon);
  }

  document.body.classList.add("page-shell");
  ensureFavicon();
  upgradeHeader();
  utilityBar();
  ticker();
  polishFooter();
})();
