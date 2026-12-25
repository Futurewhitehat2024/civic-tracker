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

  var checksEl = document.querySelector("#checks");
  var debtEl = document.querySelector("#debt");
  var monthsEl = document.querySelector("#months");
  var updatedEl = document.querySelector("#updated");
  var yearSelect = document.querySelector("#year");
  var feed = { updated: null, items: [] };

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

  function linkTitle(parent, item) {
    var href = Civic.safeUrl(item.url);
    var title = item.title || "Untitled";
    if (!href) {
      parent.textContent = title;
      return;
    }
    var link = document.createElement("a");
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = title;
    parent.appendChild(link);
  }

  function selectedYear() {
    return yearSelect ? yearSelect.value : "";
  }

  function inYear(item) {
    var year = selectedYear();
    if (!year || !item.fiscalYear) {
      return true;
    }
    return item.fiscalYear === year;
  }

  function renderChecks(items) {
    var shown = items.filter(function (item) {
      return item.kind === "reconciliation" && inYear(item);
    });
    checksEl.replaceChildren();
    if (shown.length === 0) {
      Civic.showMessage(checksEl, "No records in this feed.");
      return;
    }
    var list = document.createElement("ul");
    list.className = "checks";
    shown.forEach(function (item) {
      var li = document.createElement("li");
      var heading = document.createElement("h3");
      linkTitle(heading, item);
      li.appendChild(heading);
      var status = document.createElement("p");
      status.textContent = item.matched
        ? "Matched. Components add up to the published total."
        : "Difference. Components do not add up to the published total.";
      li.appendChild(status);
      var figures = document.createElement("p");
      figures.className = "meta";
      figures.textContent =
        "Components " +
        dollars(item.actual) +
        ". Published total " +
        dollars(item.expected) +
        ". Difference " +
        dollars(item.difference) +
        ". As of " +
        (item.asOf || "—") +
        ". " +
        (item.source || "");
      li.appendChild(figures);
      if (item.summary) {
        var summary = document.createElement("p");
        summary.textContent = item.summary;
        li.appendChild(summary);
      }
      list.appendChild(li);
    });
    checksEl.appendChild(list);
  }

  function renderDebt(items) {
    var shown = items.filter(function (item) {
      return item.kind === "debt";
    });
    debtEl.replaceChildren();
    if (shown.length === 0) {
      Civic.showMessage(debtEl, "No records in this feed.");
      return;
    }
    shown.forEach(function (item) {
      var article = document.createElement("article");
      article.className = "card";
      var heading = document.createElement("h3");
      linkTitle(heading, item);
      article.appendChild(heading);
      var amount = document.createElement("p");
      amount.textContent = dollars(item.amount);
      article.appendChild(amount);
      var meta = document.createElement("p");
      meta.className = "meta";
      meta.textContent = (item.source || "") + ". As of " + (item.asOf || "—") + ".";
      article.appendChild(meta);
      debtEl.appendChild(article);
    });
  }

  function renderMonths(items) {
    var shown = items.filter(function (item) {
      return item.kind === "treasury-month" && inYear(item);
    });
    monthsEl.replaceChildren();
    if (shown.length === 0) {
      Civic.showMessage(monthsEl, "No records in this feed.");
      return;
    }
    var table = document.createElement("table");
    table.className = "money-table";
    var caption = document.createElement("caption");
    caption.textContent = "Monthly receipts, outlays, and deficit or surplus. Source: Treasury Fiscal Data.";
    table.appendChild(caption);
    var head = document.createElement("thead");
    var headRow = document.createElement("tr");
    ["Month", "Receipts", "Outlays", "Deficit or surplus"].forEach(function (label, index) {
      var cell = document.createElement("th");
      cell.scope = "col";
      if (index > 0) {
        cell.className = "num";
      }
      cell.textContent = label;
      headRow.appendChild(cell);
    });
    head.appendChild(headRow);
    table.appendChild(head);
    var body = document.createElement("tbody");
    shown.forEach(function (item) {
      var row = document.createElement("tr");
      var month = document.createElement("th");
      month.scope = "row";
      linkTitle(month, item);
      row.appendChild(month);
      [item.receipts, item.outlays, item.deficit].forEach(function (value) {
        var cell = document.createElement("td");
        cell.className = "num";
        cell.textContent = dollars(value);
        row.appendChild(cell);
      });
      body.appendChild(row);
    });
    table.appendChild(body);
    var scroller = document.createElement("div");
    scroller.className = "table-scroll";
    scroller.tabIndex = 0;
    scroller.setAttribute("role", "region");
    scroller.setAttribute("aria-label", "Monthly Treasury Statement");
    scroller.appendChild(table);
    monthsEl.appendChild(scroller);
    var note = document.createElement("p");
    note.className = "meta";
    var sample = shown[0];
    note.textContent =
      (sample.source || "Treasury Fiscal Data") +
      ". Statement date " +
      (sample.asOf || "—") +
      ". Each row links to the dataset.";
    monthsEl.appendChild(note);
  }

  function setKpi(id, value) {
    var node = document.getElementById(id);
    if (node) {
      node.textContent = value;
    }
  }

  function latestMonthLabel(items) {
    var months = items.filter(function (item) {
      return item.kind === "treasury-month";
    });
    var latest = months[months.length - 1];
    if (!latest) {
      return "—";
    }
    var title = String(latest.title || "");
    var parts = title.split("·");
    var monthName = parts.length > 1 ? parts[1].trim() : title;
    var year = String(latest.asOf || latest.date || "").slice(0, 4);
    if (monthName && year) {
      return monthName.slice(0, 3) + " " + year;
    }
    return title || "—";
  }

  function fillKpis(items) {
    setKpi(
      "kpi-spend-months",
      String(items.filter(function (item) { return item.kind === "treasury-month"; }).length)
    );
    setKpi(
      "kpi-spend-checks",
      String(items.filter(function (item) { return item.kind === "reconciliation"; }).length)
    );
    setKpi(
      "kpi-spend-debt",
      String(items.filter(function (item) { return item.kind === "debt"; }).length)
    );
    setKpi("kpi-spend-latest", latestMonthLabel(items));
  }

  function fillYears(items) {
    var years = [];
    items.forEach(function (item) {
      if (item.fiscalYear && years.indexOf(item.fiscalYear) === -1) {
        years.push(item.fiscalYear);
      }
    });
    years.sort();
    var current = yearSelect.value;
    yearSelect.replaceChildren();
    var all = document.createElement("option");
    all.value = "";
    all.textContent = "All years on this statement";
    yearSelect.appendChild(all);
    years.forEach(function (year) {
      var option = document.createElement("option");
      option.value = year;
      option.textContent = "FY " + year;
      yearSelect.appendChild(option);
    });
    yearSelect.value = years.indexOf(current) === -1 ? "" : current;
  }

  function render() {
    var items = Array.isArray(feed.items) ? feed.items : [];
    Civic.loadStatus()
      .then(function (status) {
        updatedEl.textContent =
          Civic.collectorStamp(status) +
          (feed.updated ? " · Treasury snapshot " + Civic.formatWhen(feed.updated) : "") +
          ".";
      })
      .catch(function () {
        updatedEl.textContent = "Figures updated " + Civic.formatWhen(feed.updated) + ".";
      });
    fillYears(items);
    fillKpis(items);
    renderChecks(items);
    renderDebt(items);
    renderMonths(items);
  }

  yearSelect.addEventListener("change", render);
  Civic.loadFeed(document.body.getAttribute("data-feed"))
    .then(function (payload) {
      feed = payload || feed;
      render();
    })
    .catch(function () {
      updatedEl.textContent = "The spending figures could not be loaded.";
      Civic.showMessage(checksEl, "The spending figures could not be loaded.");
    });
})();
