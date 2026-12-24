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
    var moon = btn.querySelector(".moon");
    var sun = btn.querySelector(".sun");
    if (moon) {
      moon.style.display = theme === "dark" ? "none" : "";
    }
    if (sun) {
      sun.style.display = theme === "dark" ? "" : "none";
    }
    btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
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
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "icon-btn";
    btn.id = "theme-toggle";
    btn.setAttribute("aria-label", "Toggle light or dark theme");
    btn.innerHTML =
      '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z"/></svg>' +
      '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
    btn.addEventListener("click", function () {
      setTheme(currentTheme() === "dark" ? "light" : "dark");
    });
    return btn;
  }

  function upgradeHeader() {
    var header = document.querySelector("header.site-header, header.masthead");
    if (!header || header.getAttribute("data-chrome") === "ready") {
      return;
    }
    header.setAttribute("data-chrome", "ready");
    var brand = header.querySelector("[data-site-name], .brand-name, .site-name");
    if (brand) {
      splitBrand(brand);
    }
    var actions = document.createElement("div");
    actions.className = "mast-actions";
    var search = document.createElement("a");
    search.className = "btn btn-ghost";
    search.href = rel("search/index.html");
    search.textContent = "Search";
    var start = document.createElement("a");
    start.className = "btn btn-primary";
    start.href = rel("coverage.html");
    start.textContent = "Start Monitoring";
    var menu = document.createElement("button");
    menu.type = "button";
    menu.className = "icon-btn menu-btn";
    menu.setAttribute("aria-label", "Menu");
    menu.innerHTML =
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>';
    menu.addEventListener("click", function () {
      header.classList.toggle("nav-open");
    });
    actions.appendChild(search);
    actions.appendChild(themeButton());
    actions.appendChild(start);
    actions.appendChild(menu);
    header.appendChild(actions);
    setTheme(currentTheme());
  }

  function utilityBar() {
    if (document.querySelector(".utility") || document.body.getAttribute("data-widget")) {
      return;
    }
    var bar = document.createElement("div");
    bar.className = "utility";
    bar.innerHTML =
      '<div class="utility-inner"><div class="l"><span class="mono" data-utility-date></span><span class="sep"></span><span style="display:inline-flex;align-items:center;gap:7px"><span class="dot"></span><span data-utility-health>Checking collectors</span></span></div><div class="r"><span class="hide-m">Jurisdiction</span><div class="seg" id="jur"><button type="button" data-j="all">Federal + Florida</button><button type="button" data-j="federal">Federal</button><button type="button" data-j="florida">Florida</button></div></div></div>';
    var header = document.querySelector("header.site-header, header.masthead");
    if (header && header.parentNode) {
      header.parentNode.insertBefore(bar, header);
    } else {
      document.body.insertBefore(bar, document.body.firstChild);
    }
    var now = new Date();
    var dateNode = bar.querySelector("[data-utility-date]");
    if (dateNode) {
      var wide = window.matchMedia("(min-width: 761px)").matches;
      dateNode.textContent = now.toLocaleDateString("en-US", wide
        ? { weekday: "long", year: "numeric", month: "long", day: "numeric" }
        : { weekday: "short", month: "short", day: "numeric", year: "numeric" });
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
            ? stamp.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })
            : "";
        var wide = window.matchMedia("(min-width: 761px)").matches;
        if (bad.length) {
          health.textContent = bad.length + " collector" + (bad.length === 1 ? "" : "s") + " need attention";
        } else if (!wide) {
          health.textContent = when ? "Live · " + when : "Live";
        } else {
          health.textContent = "All collectors healthy" + (when ? " · updated " + when : "");
        }
      })
      .catch(function () {
        var health = bar.querySelector("[data-utility-health]");
        if (health) {
          health.textContent = "Collector status unavailable";
        }
      });
  }

  function ticker() {
    if (document.querySelector(".ticker") || document.body.getAttribute("data-widget")) {
      return;
    }
    if (!document.body.classList.contains("home-briefing") && document.body.getAttribute("data-page-title") !== "Home") {
      return;
    }
    var host = document.createElement("div");
    host.className = "ticker";
    host.setAttribute("aria-label", "Live federal and Florida action strip");
    host.innerHTML =
      '<div class="ticker-inner"><div class="label"><span class="dot"></span> LIVE ACTIONS</div><div class="track"><div class="row" id="tickrow"></div></div></div>';
    var header = document.querySelector("header.site-header, header.masthead");
    if (header && header.parentNode) {
      header.parentNode.insertBefore(host, header.nextSibling);
    }
    fetch(asset("data/federal.json"), { cache: "no-cache" })
      .then(function (res) {
        return res.ok ? res.json() : { items: [] };
      })
      .then(function (feed) {
        var items = Array.isArray(feed.items) ? feed.items.slice() : [];
        items.sort(function (a, b) {
          return String(b.date || "").localeCompare(String(a.date || ""));
        });
        var row = host.querySelector("#tickrow");
        if (!row) {
          return;
        }
        var html = items.slice(0, 12).map(function (item) {
          var srcClass = item.kind === "federal_register" ? "fr" : item.jurisdiction && item.jurisdiction.level === "state" ? "fl" : "";
          var href = rel("r/" + item.kind + "/" + item.id + ".html");
          return (
            '<a class="tick" href="' +
            href +
            '"><time>' +
            (item.date || "") +
            '</time><span class="src ' +
            srcClass +
            '">' +
            (item.source || "Record") +
            "</span><b>" +
            String(item.title || "Record").replace(/</g, "") +
            "</b></a>"
          );
        }).join("");
        row.innerHTML = html + html;
      })
      .catch(function () {
        var row = host.querySelector("#tickrow");
        if (row) {
          row.textContent = "Live actions will appear when the federal feed loads.";
        }
      });
  }

  upgradeHeader();
  utilityBar();
  ticker();
})();
