(function () {
  var list = document.querySelector("#feed");
  var meta = document.querySelector("#updated");

  function render(data) {
    var items = data && Array.isArray(data.items) ? data.items : [];
    var hidden = { "house-ptr": true, "senate-efd": true };
    items = items.filter(function (item) {
      return !hidden[item && item.id];
    });
    meta.textContent = data && data.updated
      ? "Updated " + Civic.formatWhen(data.updated)
      : "Not yet updated.";
    if (items.length === 0) {
      Civic.showMessage(list, Civic.EMPTY);
      return;
    }

    var table = document.createElement("table");
    var head = document.createElement("thead");
    var headRow = document.createElement("tr");
    ["Scraper", "Last run", "Records", "Freshness", "Errors"].forEach(function (label) {
      var cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = label;
      headRow.appendChild(cell);
    });
    head.appendChild(headRow);
    table.appendChild(head);

    var body = document.createElement("tbody");
    items.forEach(function (item) {
      var row = document.createElement("tr");
      var name = document.createElement("td");
      name.textContent = item.name || item.id || "Unnamed scraper";
      var lastRun = document.createElement("td");
      lastRun.textContent = item.lastRun ? Civic.formatWhen(item.lastRun) : "Never";
      var records = document.createElement("td");
      records.textContent = typeof item.records === "number" ? String(item.records) : "Not published";
      var freshness = document.createElement("td");
      if (item.enabled === false) {
        freshness.textContent = "Turned off.";
      } else if (item.stale && item.alarm) {
        freshness.textContent = item.alarm;
      } else if (item.stale) {
        freshness.textContent = "Stale.";
      } else if (item.stale === false) {
        freshness.textContent = "Current.";
      } else {
        freshness.textContent = "Not checked.";
      }
      var errors = document.createElement("td");
      var messages = Array.isArray(item.errors) ? item.errors.filter(Boolean) : [];
      errors.textContent = messages.length ? messages.join("; ") : "None";
      row.append(name, lastRun, records, freshness, errors);
      body.appendChild(row);
    });
    table.appendChild(body);
    var scroller = document.createElement("div");
    scroller.className = "table-scroll";
    scroller.tabIndex = 0;
    scroller.setAttribute("role", "region");
    scroller.setAttribute("aria-label", "Scraper status");
    scroller.appendChild(table);
    var hint = document.createElement("p");
    hint.className = "note";
    hint.textContent = "Scroll sideways to see freshness and errors.";
    list.replaceChildren(hint, scroller);
  }

  Civic.loadFeed("data/status.json")
    .then(render)
    .catch(function () {
      meta.textContent = "";
      Civic.showMessage(list, "Could not load status data.");
    });
})();
