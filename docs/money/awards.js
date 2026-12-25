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
  var place = document.querySelector("#place");
  var feed = { updated: null, items: [] };
  var labels = { award: "Contract", grant: "Grant", agency: "Agency", naics: "NAICS sector" };
  var sortKey = "amount";
  var sortDir = -1;
  var columns = [
    ["Recipient", "title"],
    ["Type", "kind"],
    ["Agency", "agency"],
    ["State/Jurisdiction", "place"],
    ["Amount/Obligation", "amount"],
    ["As-of Date", "date"],
    ["SAM.gov", ""],
  ];

  function dollars(value) {
    if (value == null || value === "") {
      return "Amount not published";
    }
    if (value === "—") {
      return "Amount not published";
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
    if (kind.value === "org") {
      if (!item.samUrl) {
        return false;
      }
    } else if (kind.value && item.kind !== kind.value) {
      return false;
    }
    if (place && place.value === "FL") {
      var loc = String(item.place || "").toLowerCase();
      if (loc !== "fl" && loc !== "florida") {
        return false;
      }
    }
    if (place && place.value === "US") {
      var national = String(item.place || "").toLowerCase();
      if (national === "fl" || national === "florida") {
        return false;
      }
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

  function sortValue(item, key) {
    if (key === "amount") {
      return Number(item.amount || 0);
    }
    if (key === "agency") {
      return String(item.agency || item.naics || "");
    }
    if (key === "date") {
      return String(item.date || item.asOf || "");
    }
    return String(item[key] || "");
  }

  function ariaSort(key) {
    if (sortKey !== key) {
      return "none";
    }
    return sortDir === 1 ? "ascending" : "descending";
  }

  function samPills(item) {
    var sam = document.createElement("td");
    sam.className = "sam-cell";
    var samHref = Civic.safeUrl(item.samUrl);
    if (!samHref) {
      var missing = document.createElement("span");
      missing.className = "sam-missing";
      missing.textContent = "—";
      missing.title =
        item.kind === "agency"
          ? "Agency aggregate total — no single recipient UEI"
          : item.kind === "naics"
            ? "NAICS sector total — no single recipient UEI"
            : "No single recipient UEI on this row";
      sam.appendChild(missing);
      sam.setAttribute("data-label", "SAM.gov");
      return sam;
    }
    var wrap = document.createElement("span");
    wrap.className = "sam-pills";
    var verified = document.createElement("a");
    verified.className = "sam-verified";
    verified.href = samHref;
    verified.target = "_blank";
    verified.rel = "noopener noreferrer";
    verified.textContent = "Verified SAM.gov";
    wrap.appendChild(verified);
    [
      [samHref, "SAM.gov Entity", "sam-entity"],
      ["https://sam.gov/search/?index=ex", "Exclusions", "sam-exclusions"],
      ["https://sam.gov/search/?index=opp", "Opportunities", "sam-opportunities"],
    ].forEach(function (row) {
      var link = document.createElement("a");
      link.className = "sam-pill " + row[2];
      link.href = row[0];
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = row[1];
      wrap.appendChild(link);
    });
    sam.appendChild(wrap);
    sam.setAttribute("data-label", "SAM.gov");
    return sam;
  }

  function render() {
    var items = (feed.items || []).filter(matches);
    if (window.CivicDedupe) {
      items = CivicDedupe.unique(items);
    }
    items = items.slice().sort(function (a, b) {
      var av = sortValue(a, sortKey);
      var bv = sortValue(b, sortKey);
      if (av < bv) {
        return -1 * sortDir;
      }
      if (av > bv) {
        return sortDir;
      }
      return 0;
    });
    list.replaceChildren();
    var summary = document.querySelector("#award-summary");
    if (summary) {
      summary.textContent =
        "Showing " +
        items.length +
        " of " +
        (feed.items || []).length +
        " published rows. Sorted by " +
        sortKey +
        (sortDir === 1 ? " ascending." : " descending.");
    }
    if (items.length === 0) {
      Civic.showMessage(list, "No award rows match these filters.", function () {
        search.value = "";
        kind.value = "";
        if (place) {
          place.value = "";
        }
        syncQuickTabs();
        render();
      });
      return;
    }
    var table = document.createElement("table");
    table.className = "money-table awards-table";
    var caption = document.createElement("caption");
    caption.textContent = "USAspending obligations. Each name links to the official record.";
    table.appendChild(caption);
    var head = document.createElement("thead");
    var headRow = document.createElement("tr");
    columns.forEach(function (pair, index) {
      var cell = document.createElement("th");
      cell.scope = "col";
      if (index === 4) {
        cell.className = "num";
      }
      if (pair[1]) {
        cell.setAttribute("aria-sort", ariaSort(pair[1]));
        var button = document.createElement("button");
        button.type = "button";
        button.className = "sort" + (sortKey === pair[1] ? " is-active" : "");
        button.setAttribute("data-sort", pair[1]);
        var label = document.createElement("span");
        label.textContent = pair[0];
        var arrow = document.createElement("span");
        arrow.className = "sort-arrow";
        arrow.setAttribute("aria-hidden", "true");
        arrow.textContent = sortKey === pair[1] ? (sortDir === 1 ? "▲" : "▼") : "↕";
        button.appendChild(label);
        button.appendChild(arrow);
        function toggleSort() {
          if (sortKey === pair[1]) {
            sortDir = sortDir * -1;
          } else {
            sortKey = pair[1];
            sortDir = pair[1] === "amount" || pair[1] === "date" ? -1 : 1;
          }
          render();
        }
        button.addEventListener("click", toggleSort);
        cell.addEventListener("click", function (event) {
          if (event.target === button || button.contains(event.target)) {
            return;
          }
          toggleSort();
        });
        cell.appendChild(button);
      } else {
        cell.textContent = pair[0];
      }
      headRow.appendChild(cell);
    });
    head.appendChild(headRow);
    table.appendChild(head);
    var body = document.createElement("tbody");
    items.forEach(function (item) {
      var row = document.createElement("tr");
      var name = document.createElement("th");
      name.scope = "row";
      name.setAttribute("data-label", "Recipient");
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
      type.setAttribute("data-label", "Type");
      type.textContent = labels[item.kind] || item.kind;
      row.appendChild(type);
      var who = document.createElement("td");
      who.setAttribute("data-label", "Agency");
      who.textContent = item.agency || (item.naics ? "NAICS " + item.naics : "Listed on the official record");
      row.appendChild(who);
      var placeCell = document.createElement("td");
      placeCell.setAttribute("data-label", "State/Jurisdiction");
      placeCell.textContent = item.place || "United States";
      row.appendChild(placeCell);
      var amount = document.createElement("td");
      amount.className = "num";
      amount.setAttribute("data-label", "Amount/Obligation");
      amount.textContent = dollars(item.amount);
      row.appendChild(amount);
      var asOf = document.createElement("td");
      asOf.className = "num as-of";
      asOf.setAttribute("data-label", "As-of Date");
      asOf.textContent = item.date || item.asOf || "Date listed on the official record";
      row.appendChild(asOf);
      row.appendChild(samPills(item));
      body.appendChild(row);
    });
    table.appendChild(body);
    list.appendChild(table);
  }

  function syncQuickTabs() {
    var active = "all";
    if (place && place.value === "FL" && !kind.value) {
      active = "florida";
    } else if (kind.value === "org" && !(place && place.value)) {
      active = "org";
    } else if (kind.value === "agency" && !(place && place.value)) {
      active = "agency";
    } else if (kind.value === "naics" && !(place && place.value)) {
      active = "naics";
    } else if (!kind.value && !(place && place.value)) {
      active = "all";
    } else {
      active = "";
    }
    document.querySelectorAll(".award-tab").forEach(function (tab) {
      var on = tab.getAttribute("data-quick") === active;
      tab.classList.toggle("on", on);
      tab.setAttribute("aria-pressed", on ? "true" : "false");
    });
    var quick = document.querySelector("#award-quick");
    if (quick && active) {
      quick.value = active;
    }
  }

  function applyQuick(name) {
    if (name === "org") {
      kind.value = "org";
      if (place) {
        place.value = "";
      }
    } else if (name === "agency") {
      kind.value = "agency";
      if (place) {
        place.value = "";
      }
    } else if (name === "florida") {
      kind.value = "";
      if (place) {
        place.value = "FL";
      }
    } else if (name === "naics") {
      kind.value = "naics";
      if (place) {
        place.value = "";
      }
    } else {
      kind.value = "";
      if (place) {
        place.value = "";
      }
    }
    syncQuickTabs();
    render();
  }

  search.addEventListener("input", render);
  kind.addEventListener("change", function () {
    syncQuickTabs();
    render();
  });
  if (place) {
    place.addEventListener("change", function () {
      syncQuickTabs();
      render();
    });
  }
  document.querySelectorAll(".award-tab").forEach(function (tab) {
    tab.addEventListener("click", function () {
      applyQuick(tab.getAttribute("data-quick") || "all");
    });
  });
  var quickSelect = document.querySelector("#award-quick");
  if (quickSelect) {
    quickSelect.addEventListener("change", function () {
      applyQuick(quickSelect.value || "all");
    });
  }
  syncQuickTabs();
  Civic.loadFeed(document.body.getAttribute("data-feed"))
    .then(function (payload) {
      feed = payload || feed;
      var rows = feed.items || [];
      var samCount = rows.filter(function (item) { return item.samUrl; }).length;
      var flCount = rows.filter(function (item) {
        var loc = String(item.place || "").toLowerCase();
        return loc === "fl" || loc === "florida";
      }).length;
      var naicsCount = rows.filter(function (item) { return item.kind === "naics"; }).length;
      var rowEl = document.querySelector("#kpi-award-rows");
      var samEl = document.querySelector("#kpi-award-sam");
      var flEl = document.querySelector("#kpi-award-fl");
      var naicsEl = document.querySelector("#kpi-award-naics");
      if (rowEl) rowEl.textContent = String(rows.length);
      if (samEl) samEl.textContent = String(samCount);
      if (flEl) flEl.textContent = String(flCount);
      if (naicsEl) naicsEl.textContent = String(naicsCount);
      Civic.loadStatus()
        .then(function (status) {
          var snapshot = feed.updated ? Civic.formatWhen(feed.updated) : "the published award file";
          updatedEl.textContent =
            Civic.collectorStamp(status) +
            " · USAspending snapshot " +
            snapshot +
            ". The As-of Date column is the end of the 12-month window.";
        })
        .catch(function () {
          updatedEl.textContent =
            "Collector run from the latest completed pass · USAspending snapshot " +
            (feed.updated ? Civic.formatWhen(feed.updated) : "from the published award file") +
            ".";
        });
      render();
    })
    .catch(function () {
      updatedEl.textContent = "The award figures could not be loaded.";
      Civic.showMessage(list, "The award figures could not be loaded.");
    });
})();
