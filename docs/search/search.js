(function () {
  var input = document.querySelector("#q");
  var results = document.querySelector("#results");
  var meta = document.querySelector("#as-of");
  var form = document.querySelector("#search-form");
  var index = null;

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

  function render() {
    var query = input.value.trim();
    if (!query) {
      showStatus("Type a bill number, title, or source.");
      return;
    }
    var hits = window.CivicSearch.search(index, query, 50);
    var source = "";
    try {
      source = new URLSearchParams(location.search).get("source") || "";
    } catch (err) {
      source = "";
    }
    if (source) {
      hits = hits.filter(function (item) {
        var blob = [item.source, item.kind, item.place].join(" ").toLowerCase();
        if (source === "awards") {
          return blob.indexOf("usaspending") !== -1 || item.kind === "award" || item.kind === "grant";
        }
        if (source === "federal-register") {
          return item.kind === "federal_register";
        }
        if (source === "congress") {
          return blob.indexOf("congress") !== -1 || item.kind === "bill" || item.kind === "vote";
        }
        if (source === "florida") {
          return blob.indexOf("florida") !== -1 || item.kind === "meeting" || item.kind === "fl-bill";
        }
        return true;
      });
    }
    hits = hits.slice().sort(function (a, b) {
      var aq = query.toLowerCase();
      var as = String(a.identifier || "").toLowerCase() === aq || String(a.title || "").toLowerCase().indexOf(aq) === 0 ? 0 : 1;
      var bs = String(b.identifier || "").toLowerCase() === aq || String(b.title || "").toLowerCase().indexOf(aq) === 0 ? 0 : 1;
      return as - bs || String(b.date || "").localeCompare(String(a.date || ""));
    });
    if (!hits.length) {
      showStatus("No records match.");
      return;
    }
    results.replaceChildren();
    var list = document.createElement("ul");
    list.className = "link-list";
    hits.forEach(function (item) {
      var row = document.createElement("li");
      var link = document.createElement("a");
      var href = item.href || "#";
      if (href.indexOf("../") === 0 && !/\/search(\/|$)/.test(location.pathname)) {
        href = href.replace(/^\.\.\//, "");
      }
      link.href = href;
      link.setAttribute("data-official", "1");
      link.textContent = item.title || "Untitled";
      row.appendChild(link);
      var detail = [item.identifier, item.date, item.source].filter(Boolean).join(" · ");
      if (item.official) {
        detail += (detail ? " · " : "") + "Official source";
      }
      if (detail) {
        row.appendChild(document.createTextNode(" · " + detail));
      }
      if (item.official) {
        var official = document.createElement("a");
        official.href = item.official;
        official.target = "_blank";
        official.rel = "noopener noreferrer";
        official.textContent = " Official record";
        row.appendChild(official);
      }
      list.appendChild(row);
    });
    results.appendChild(list);
  }

  input.addEventListener("input", function () {
    if (index) {
      render();
    }
  });

  try {
    var params = new URLSearchParams(location.search);
    var initial = params.get("q");
    if (initial) {
      input.value = initial;
    }
  } catch (err) {
    /* Query bootstrap is optional. */
  }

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
        meta.textContent = index.asOf ? "As of " + index.asOf + "." : "No snapshot time is recorded.";
      }
      render();
    })
    .catch(function () {
      if (meta) {
        meta.textContent = "";
      }
      showStatus("The search index could not be loaded.");
    });
})();
