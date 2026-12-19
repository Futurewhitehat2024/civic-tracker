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
  var search = document.querySelector("#q");
  var kind = document.querySelector("#kind");
  var feed = { updated: null, items: [] };
  var labels = { award: "Contract", grant: "Grant", agency: "Agency", naics: "NAICS sector" };

  function dollars(value) {
    if (value == null || value === "") {
      return "—";
    }
    var text = String(value);
    var negative = text.charAt(0) === "-";
    var parts = (negative ? text.slice(1) : text).split(".");
    var whole = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    var cents = (parts[1] || "00").slice(0, 2);
    while (cents.length < 2) {
      cents += "0";
    }
    return (negative ? "-$" : "$") + whole + "." + cents;
  }

  function matches(item) {
    if (kind.value && item.kind !== kind.value) {
      return false;
    }
    var query = search.value.trim().toLowerCase();
    if (!query) {
      return true;
    }
    return [item.title, item.company, item.agency, item.naics, item.summary]
      .join(" ")
      .toLowerCase()
      .indexOf(query) !== -1;
  }

  function render() {
    var items = (feed.items || []).filter(matches);
    list.replaceChildren();
    if (items.length === 0) {
      Civic.showMessage(list, "No records in this feed.");
      return;
    }
    var table = document.createElement("table");
    table.className = "money-table";
    var caption = document.createElement("caption");
    caption.textContent = "USAspending obligations. Each name links to the official record.";
    table.appendChild(caption);
    var head = document.createElement("thead");
    var headRow = document.createElement("tr");
    ["Record", "Type", "Agency or NAICS sector", "Amount", "As of"].forEach(function (label, index) {
      var cell = document.createElement("th");
      cell.scope = "col";
      if (index === 3) {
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
        link.textContent = item.title || "Record";
        name.appendChild(link);
      } else {
        name.textContent = item.title || "Record";
      }
      row.appendChild(name);
      var type = document.createElement("td");
      type.textContent = labels[item.kind] || item.kind;
      row.appendChild(type);
      var who = document.createElement("td");
      who.textContent = item.agency || (item.naics ? "NAICS " + item.naics : "—");
      row.appendChild(who);
      var amount = document.createElement("td");
      amount.className = "num";
      amount.textContent = dollars(item.amount);
      row.appendChild(amount);
      var asOf = document.createElement("td");
      asOf.textContent = item.asOf || item.date || "—";
      row.appendChild(asOf);
      body.appendChild(row);
    });
    table.appendChild(body);
    list.appendChild(table);
  }

  search.addEventListener("input", render);
  kind.addEventListener("change", render);
  Civic.loadFeed(document.body.getAttribute("data-feed"))
    .then(function (payload) {
      feed = payload || feed;
      updatedEl.textContent =
        "Figures updated " +
        Civic.formatWhen(feed.updated) +
        ". Source: USAspending. The As of column is the end of the 12-month window.";
      render();
    })
    .catch(function () {
      updatedEl.textContent = "The award figures could not be loaded.";
      Civic.showMessage(list, "The award figures could not be loaded.");
    });
})();
