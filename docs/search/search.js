(function () {
  var input = document.querySelector("#q");
  var results = document.querySelector("#results");
  var meta = document.querySelector("#as-of");
  var form = document.querySelector("#search-form");
  var summary = document.querySelector("#search-summary");
  var index = null;
  var sourceFilter = "";

  if (!input || !results || !window.CivicSearch) {
    return;
  }
  if (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
    });
  }

  function showStatus(text) {
    results.replaceChildren();
    var note = document.createElement("p");
    note.className = "empty";
    note.setAttribute("role", "status");
    note.textContent = text;
    results.appendChild(note);
  }

  function sourceLabel(source) {
    if (source === "awards") {
      return "USAspending Award";
    }
    if (source === "federal-register") {
      return "Federal Register";
    }
    if (source === "congress") {
      return "Congress.gov";
    }
    if (source === "florida-legislature") {
      return "Florida Legislature";
    }
    if (source === "florida-county") {
      return "Florida County";
    }
    return "";
  }

  function hideSummary() {
    if (!summary) {
      return;
    }
    summary.hidden = true;
    summary.replaceChildren();
  }

  function showSummary(count, query) {
    if (!summary) {
      return;
    }
    var filtered = Boolean(query || sourceFilter);
    if (!filtered) {
      hideSummary();
      return;
    }
    summary.hidden = false;
    summary.replaceChildren();
    var text = document.createElement("span");
    if (query) {
      text.textContent =
        "Showing " + count + " matching records for \"" + query + "\"";
    } else {
      text.textContent = "Showing " + count + " records in " + sourceLabel(sourceFilter);
    }
    summary.appendChild(text);
    var clear = document.createElement("button");
    clear.type = "button";
    clear.className = "clear-filters";
    clear.textContent = "Clear filters";
    clear.addEventListener("click", function () {
      input.value = "";
      sourceFilter = "";
      setChipState();
      render();
    });
    summary.appendChild(clear);
  }

  function fillSearchKpis(feed) {
    var docs = feed && Array.isArray(feed.docs) ? feed.docs : [];
    var congress = 0;
    var rules = 0;
    var florida = 0;
    docs.forEach(function (item) {
      var source = String((item && item.source) || "");
      if (source === "Congress.gov") {
        congress += 1;
      } else if (source === "Federal Register") {
        rules += 1;
      } else if (source.indexOf("Florida") !== -1) {
        florida += 1;
      }
    });
    var records = document.querySelector("#kpi-search-records");
    var congressEl = document.querySelector("#kpi-search-congress");
    var rulesEl = document.querySelector("#kpi-search-fr");
    var floridaEl = document.querySelector("#kpi-search-fl");
    if (records) {
      records.textContent = docs.length.toLocaleString("en-US");
    }
    if (congressEl) {
      congressEl.textContent = congress.toLocaleString("en-US");
    }
    if (rulesEl) {
      rulesEl.textContent = rules.toLocaleString("en-US");
    }
    if (floridaEl) {
      floridaEl.textContent = florida.toLocaleString("en-US");
    }
  }

  function docsForSource() {
    var docs = index && Array.isArray(index.docs) ? index.docs : [];
    return docs.filter(function (item) {
      return matchesSource(item, sourceFilter);
    });
  }

  function formatDay(value) {
    var raw = String(value || "").slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
      return "";
    }
    var parsed = new Date(raw + "T12:00:00");
    if (Number.isNaN(parsed.getTime())) {
      return raw;
    }
    return parsed.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  }

  function formatEastern(value) {
    var stamp = new Date(value);
    if (Number.isNaN(stamp.getTime())) {
      return "";
    }
    var formatted = stamp.toLocaleString("en-US", {
      timeZone: "America/New_York",
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
    return "Updated " + formatted + " ET";
  }

  function sourceBadge(item) {
    var kind = item.kind || "";
    var source = String(item.source || "");
    if (kind === "award" || kind === "grant" || kind === "agency" || kind === "naics" || source.indexOf("USAspending") !== -1) {
      return "USAspending Award";
    }
    if (kind === "federal_register" || source.indexOf("Federal Register") !== -1) {
      return "Federal Register";
    }
    if (kind === "fl-bill" || source.indexOf("Florida Legislature") !== -1) {
      return "Florida Legislature";
    }
    if (kind === "meeting" || source.toLowerCase().indexOf("county") !== -1) {
      return "Florida County";
    }
    if (kind === "bill" || kind === "vote" || source.indexOf("Congress") !== -1) {
      return "Congress.gov";
    }
    return source || "Public record";
  }

  function publicIdentifier(item) {
    var ident = String(item.identifier || "");
    if (!ident || /^usa-(award|grant|agency|naics)-/i.test(ident) || /CONT_AWD_/i.test(ident)) {
      return "";
    }
    return ident;
  }

  function money(value) {
    var amount = Number(value);
    if (!Number.isFinite(amount) || amount <= 0) {
      return "";
    }
    if (amount >= 1e9) {
      return (amount / 1e9).toFixed(1).replace(/\.0$/, "") + " billion USD";
    }
    if (amount >= 1e6) {
      return (amount / 1e6).toFixed(1).replace(/\.0$/, "") + " million USD";
    }
    return amount.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  }

  function recordHref(item) {
    var href = item.href || "#";
    if (href.indexOf("../") === 0 && !/\/search(\/|$)/.test(location.pathname)) {
      href = href.replace(/^\.\.\//, "");
    }
    return href;
  }

  function matchesSource(item, source) {
    if (!source) {
      return true;
    }
    var blob = [item.source, item.kind, item.place].join(" ").toLowerCase();
    if (source === "awards") {
      return blob.indexOf("usaspending") !== -1 || item.kind === "award" || item.kind === "grant" || item.kind === "agency" || item.kind === "naics";
    }
    if (source === "federal-register") {
      return item.kind === "federal_register";
    }
    if (source === "congress") {
      return blob.indexOf("congress") !== -1 || item.kind === "bill" || item.kind === "vote";
    }
    if (source === "florida-legislature") {
      return item.kind === "fl-bill" || blob.indexOf("florida legislature") !== -1;
    }
    if (source === "florida-county") {
      return item.kind === "meeting" || blob.indexOf("county") !== -1;
    }
    if (source === "florida") {
      return blob.indexOf("florida") !== -1 || item.kind === "meeting" || item.kind === "fl-bill";
    }
    return true;
  }

  function setChipState() {
    document.querySelectorAll(".search-chip").forEach(function (chip) {
      var active = (chip.getAttribute("data-source") || "") === sourceFilter;
      chip.classList.toggle("on", active);
      chip.setAttribute("aria-pressed", active ? "true" : "false");
    });
    var sourceSelect = document.querySelector("#search-source");
    if (sourceSelect) {
      sourceSelect.value = sourceFilter;
    }
  }

  function render() {
    var query = input.value.trim();
    if (!query && !sourceFilter) {
      hideSummary();
      showStatus("Type a bill number, title, award, or county to search the published index.");
      return;
    }
    var hits;
    if (query) {
      hits = window.CivicSearch.search(index, query, 50).filter(function (item) {
        return matchesSource(item, sourceFilter);
      });
      hits = hits.slice().sort(function (a, b) {
        var aq = query.toLowerCase();
        var as = String(a.identifier || "").toLowerCase() === aq || String(a.title || "").toLowerCase().indexOf(aq) === 0 ? 0 : 1;
        var bs = String(b.identifier || "").toLowerCase() === aq || String(b.title || "").toLowerCase().indexOf(aq) === 0 ? 0 : 1;
        return as - bs || String(b.date || "").localeCompare(String(a.date || ""));
      });
    } else {
      hits = docsForSource()
        .slice()
        .sort(function (a, b) {
          return String(b.date || "").localeCompare(String(a.date || ""));
        })
        .slice(0, 50);
    }
    showSummary(hits.length, query);
    if (!hits.length) {
      results.replaceChildren();
      var empty = document.createElement("div");
      empty.className = "empty empty-reset";
      empty.setAttribute("role", "status");
      var note = document.createElement("p");
      note.textContent = "No records match these filters.";
      empty.appendChild(note);
      var reset = document.createElement("button");
      reset.type = "button";
      reset.className = "btn btn-ghost";
      reset.textContent = "Reset filters";
      reset.addEventListener("click", function () {
        input.value = "";
        sourceFilter = "";
        setChipState();
        render();
        input.focus();
      });
      empty.appendChild(reset);
      results.appendChild(empty);
      return;
    }
    results.replaceChildren();
    var list = document.createElement("div");
    list.className = "result-list";
    hits.forEach(function (item) {
      var card = document.createElement("article");
      card.className = "result-card";
      var top = document.createElement("div");
      top.className = "result-top";
      var badge = document.createElement("span");
      badge.className = "src";
      badge.textContent = sourceBadge(item);
      top.appendChild(badge);
      var day = formatDay(item.date);
      if (day) {
        var time = document.createElement("time");
        time.dateTime = String(item.date).slice(0, 10);
        time.textContent = day;
        top.appendChild(time);
      }
      card.appendChild(top);
      var title = document.createElement("h2");
      var link = document.createElement("a");
      link.href = recordHref(item);
      link.textContent = item.title || "Untitled record";
      title.appendChild(link);
      card.appendChild(title);
      var metaBits = [publicIdentifier(item), item.agency, item.place, money(item.amount)].filter(Boolean);
      if (metaBits.length) {
        var detail = document.createElement("p");
        detail.className = "meta";
        detail.textContent = metaBits.join(" · ");
        card.appendChild(detail);
      }
      if (item.official) {
        var official = document.createElement("a");
        official.className = "official-link";
        official.href = item.official;
        official.target = "_blank";
        official.rel = "noopener noreferrer";
        official.textContent = "Official source";
        card.appendChild(official);
      }
      list.appendChild(card);
    });
    results.appendChild(list);
  }

  input.addEventListener("input", function () {
    if (index) {
      render();
    }
  });
  input.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      input.value = "";
      sourceFilter = "";
      setChipState();
      if (index) {
        render();
      }
    }
  });

  document.querySelectorAll(".search-chip").forEach(function (chip) {
    chip.addEventListener("click", function () {
      sourceFilter = chip.getAttribute("data-source") || "";
      setChipState();
      if (index) {
        render();
      }
    });
  });
  var sourceSelect = document.querySelector("#search-source");
  if (sourceSelect) {
    sourceSelect.addEventListener("change", function () {
      sourceFilter = sourceSelect.value || "";
      setChipState();
      if (index) {
        render();
      }
    });
  }

  try {
    var params = new URLSearchParams(location.search);
    var initial = params.get("q");
    if (initial) {
      input.value = initial;
    }
    sourceFilter = params.get("source") || "";
  } catch (err) {
    /* Query bootstrap is optional. */
  }
  setChipState();

  var indexUrl = /\/search\/(?:index\.html)?$/.test(location.pathname)
    ? "index.json"
    : "search/index.json";
  fetch(indexUrl, { cache: "no-cache" })
    .then(function (res) {
      if (!res.ok) {
        throw new Error("HTTP " + res.status);
      }
      return res.json();
    })
    .then(function (json) {
      index = json && typeof json === "object" ? json : { docs: [], terms: {} };
      if (meta) {
        meta.textContent = index.asOf ? formatEastern(index.asOf) : "No snapshot time is recorded.";
      }
      fillSearchKpis(index);
      render();
    })
    .catch(function () {
      if (meta) {
        meta.textContent = "";
      }
      showStatus("The search index could not be loaded.");
    });
})();
