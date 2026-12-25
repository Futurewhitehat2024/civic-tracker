(function () {
  var list = document.querySelector("#feed");
  var meta = document.querySelector("#updated");

  function cell(text) {
    var item = document.createElement("td");
    item.textContent = text;
    return item;
  }

  function render(data) {
    var hidden = { "house-ptr": true, "senate-efd": true };
    var sources = data && Array.isArray(data.sources) ? data.sources : [];
    sources = sources.filter(function (source) {
      return !hidden[source && source.id];
    });
    Civic.loadStatus()
      .then(function (status) {
        meta.textContent = Civic.collectorStamp(status) + ".";
      })
      .catch(function () {
        meta.textContent = data && data.updated
          ? "As of " + Civic.formatWhen(data.updated) + "."
          : "Not yet updated.";
      });
    Civic.loadFeed("data/county-coverage.json")
      .then(function (coverage) {
        var note = document.querySelector("#county-coverage-note");
        if (!note || !coverage || !coverage.summary) {
          return;
        }
        var live = coverage.summary.liveCount || (coverage.summary.live || []).length;
        var listed = coverage.summary.listedCount || (coverage.summary.listed || []).length;
        note.textContent =
          live +
          " Florida counties have live meeting or agenda feeds. " +
          listed +
          " counties are listed with statewide Florida Legislature and federal coverage, without a live county meeting feed.";
        var liveKpi = document.getElementById("kpi-coverage-live");
        var listedKpi = document.getElementById("kpi-coverage-listed");
        if (liveKpi) liveKpi.textContent = String(live);
        if (listedKpi) listedKpi.textContent = String(listed);
      })
      .catch(function () {
        return null;
      });
    var currentCount = sources.filter(function (source) {
      return source.enabled !== false && !source.stale;
    }).length;
    var sourcesKpi = document.getElementById("kpi-coverage-sources");
    var currentKpi = document.getElementById("kpi-coverage-current");
    if (sourcesKpi) sourcesKpi.textContent = String(sources.length);
    if (currentKpi) currentKpi.textContent = String(currentCount);
    if (sources.length === 0) {
      Civic.showMessage(list, "No sources are listed.");
      return;
    }

    var table = document.createElement("table");
    table.className = "coverage-table";
    var caption = document.createElement("caption");
    caption.textContent = "Official sources and freshness";
    caption.className = "note";
    table.appendChild(caption);

    var head = document.createElement("thead");
    var headRow = document.createElement("tr");
    ["Source", "Last run", "Latest record", "Published records", "Status", "Terms"].forEach(function (label) {
      var column = document.createElement("th");
      column.scope = "col";
      column.textContent = label;
      headRow.appendChild(column);
    });
    head.appendChild(headRow);
    table.appendChild(head);

    var body = document.createElement("tbody");
    sources.forEach(function (source) {
      var row = document.createElement("tr");
      var name = document.createElement("td");
      var title = document.createElement("span");
      title.textContent = source.name || source.id || "Unnamed source";
      name.appendChild(title);
      if (source.attribution) {
        var credit = document.createElement("div");
        credit.className = "note";
        credit.textContent = source.attribution;
        name.appendChild(credit);
      }
      var status = document.createElement("td");
      if (source.enabled === false) {
        status.textContent = "Turned off.";
      } else if (source.stale) {
        status.textContent = source.alarm || "Stale.";
      } else {
        status.textContent = "Current.";
      }
      var terms = document.createElement("td");
      var termsUrl = Civic.safeUrl(source.termsUrl);
      if (termsUrl) {
        var link = document.createElement("a");
        link.href = termsUrl;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "Terms for " + (source.name || "this source");
        terms.appendChild(link);
      } else {
        terms.textContent = "Terms not published";
      }
      row.append(
        name,
        cell(source.lastRun ? Civic.formatWhen(source.lastRun) : "Never"),
        cell(source.latestRecordDate || "No dated record"),
        cell(typeof source.recordCount === "number" ? String(source.recordCount) : "Not counted"),
        status,
        terms
      );
      body.appendChild(row);
    });
    table.appendChild(body);
    var scroller = document.createElement("div");
    scroller.className = "table-scroll";
    scroller.tabIndex = 0;
    scroller.setAttribute("role", "region");
    scroller.setAttribute("aria-label", "Official sources and freshness");
    scroller.appendChild(table);
    list.replaceChildren(scroller);
  }

  Civic.loadFeed("data/coverage.json")
    .then(render)
    .catch(function () {
      meta.textContent = "";
      Civic.showMessage(list, "Could not load coverage data.");
    });
})();
