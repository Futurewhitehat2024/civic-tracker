(function () {
  var flagName = document.body.getAttribute("data-flag");
  var flags = window.GW_FLAGS || {};
  var dashboard = document.querySelector("#dashboard");
  if (!flagName || flags[flagName] !== true) {
    if (dashboard) {
      dashboard.replaceChildren();
    }
    return;
  }

  var list = document.querySelector("#feed");
  var updatedEl = document.querySelector("#updated");

  function render(feed) {
    var items = Array.isArray(feed.items) ? feed.items : [];
    list.replaceChildren();
    updatedEl.textContent = "Figures updated " + Civic.formatWhen(feed.updated) + ".";
    if (items.length === 0) {
      Civic.showMessage(list, "No records in this feed.");
      return;
    }
    var table = document.createElement("table");
    table.className = "money-table";
    var caption = document.createElement("caption");
    caption.textContent = "Published interest rates. Each name links to the official series.";
    table.appendChild(caption);
    var head = document.createElement("thead");
    var headRow = document.createElement("tr");
    ["Rate", "Percent", "As of", "Source"].forEach(function (label, index) {
      var cell = document.createElement("th");
      cell.scope = "col";
      if (index === 1) {
        cell.className = "num";
      }
      cell.textContent = label;
      headRow.appendChild(cell);
    });
    head.appendChild(headRow);
    table.appendChild(head);
    var body = document.createElement("tbody");
    items.forEach(function (item) {
      var row = document.createElement("tr");
      var name = document.createElement("th");
      name.scope = "row";
      var href = Civic.safeUrl(item.url);
      if (href) {
        var link = document.createElement("a");
        link.href = href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = item.title || "Rate";
        name.appendChild(link);
      } else {
        name.textContent = item.title || "Rate";
      }
      row.appendChild(name);
      var percent = document.createElement("td");
      percent.className = "num";
      percent.textContent = item.amount == null ? "—" : item.amount + "%";
      row.appendChild(percent);
      var asOf = document.createElement("td");
      asOf.textContent = item.asOf || item.date || "—";
      row.appendChild(asOf);
      var source = document.createElement("td");
      source.textContent = item.source || "";
      row.appendChild(source);
      body.appendChild(row);
    });
    table.appendChild(body);
    list.appendChild(table);
  }

  Civic.loadFeed(document.body.getAttribute("data-feed"))
    .then(render)
    .catch(function () {
      updatedEl.textContent = "The interest rates could not be loaded.";
      Civic.showMessage(list, "The interest rates could not be loaded.");
    });
})();
