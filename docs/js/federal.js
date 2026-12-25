(function () {
  var list = document.querySelector("#feed");
  var search = document.querySelector("#q");
  var kind = document.querySelector("#kind");
  var meta = document.querySelector("#updated");
  var data = { updated: null, items: [] };
  var notices = null;

  var kindLabels = {
    bill: "Bill",
    vote: "Vote",
    executive_order: "Executive order",
    federal_register: "Federal Register",
  };

  var partyLabels = {
    democratic: "Democratic",
    republican: "Republican",
    independent: "Independent",
  };
  var castLabels = {
    yea: "yea",
    nay: "nay",
    present: "present",
    notVoting: "not voting",
  };

  function partyLine(tallies) {
    if (!tallies || typeof tallies !== "object") {
      return "";
    }
    return Object.keys(tallies).map(function (party) {
      var row = tallies[party];
      if (!row || typeof row !== "object") {
        return "";
      }
      var bits = Object.keys(row).map(function (key) {
        var count = row[key];
        if (typeof count !== "number") {
          return "";
        }
        return count + " " + (castLabels[key] || key);
      }).filter(Boolean);
      var label = partyLabels[party] || party;
      return bits.length ? label + " " + bits.join(", ") : "";
    }).filter(Boolean).join("; ");
  }

  function matches(item) {
    if (kind.value && kind.value !== "notice" && item.kind !== kind.value) {
      return false;
    }
    var query = search.value.trim().toLowerCase();
    if (!query) {
      return true;
    }
    var haystack = [item.title, item.summary, item.identifier, item.source, item.documentType, item.id]
      .join(" ")
      .toLowerCase();
    return haystack.indexOf(query) !== -1;
  }

  function currentFeed() {
    if (kind.value === "notice") {
      return notices || { updated: null, items: [] };
    }
    return data;
  }

  function render() {
    var source = currentFeed();
    var items = Array.isArray(source.items) ? source.items : [];
    if (window.CivicDedupe) {
      items = CivicDedupe.unique(items);
    }
    if (kind.value === "notice") {
      items = items.filter(function (item) {
        return item.documentType === "Notice";
      });
    }
    if (items.length === 0) {
      Civic.showMessage(list, Civic.EMPTY);
      return;
    }
    var shown = items.filter(matches);
    if (shown.length === 0) {
      Civic.showMessage(list, "No items match these filters.", function () {
        if (search) {
          search.value = "";
        }
        if (kind) {
          kind.value = "";
        }
        render();
      });
      return;
    }
    var skeleton = document.querySelector("#feed-skeleton");
    if (skeleton) {
      skeleton.remove();
    }
    var prerender = document.querySelector("#prerender-feed");
    if (prerender) {
      prerender.hidden = true;
    }
    list.replaceChildren();
    shown.forEach(function (item) {
      var article = document.createElement("article");
      article.className = "card";
      var heading = document.createElement("h2");
      var href = Civic.safeUrl(item.url);
      var title = item.title || "Untitled";
      if (href) {
        var link = document.createElement("a");
        link.href = href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = title;
        heading.appendChild(link);
      } else {
        heading.textContent = title;
      }
      article.appendChild(heading);

      var details = document.createElement("p");
      details.className = "meta";
      details.textContent = [
        kindLabels[item.kind] || item.kind,
        item.documentType,
        item.identifier,
        item.date,
        item.chamber,
        item.source,
      ]
        .filter(Boolean)
        .join(" · ");
      article.appendChild(details);

      var cite = document.createElement("p");
      cite.className = "meta";
      cite.setAttribute("data-disclosure", "d2");
      var retrieved = source.updated ? Civic.formatWhen(source.updated) : "[DATE TIME]";
      cite.textContent =
        "Source: " +
        (item.source || "[AGENCY]") +
        ". Date " +
        (item.date || "listed on the official record") +
        ". Retrieved " +
        retrieved +
        ".";
      article.appendChild(cite);
      var report = document.createElement("p");
      var reportLink = document.createElement("a");
      reportLink.href = "corrections.html";
      reportLink.textContent = "Report an error";
      report.appendChild(reportLink);
      article.appendChild(report);

      var parties = partyLine(item.partyTallies);
      if (parties) {
        var tally = document.createElement("p");
        tally.className = "meta";
        tally.textContent = parties;
        article.appendChild(tally);
      }

      var facts = [];
      if (Array.isArray(item.agencies) && item.agencies.length) {
        facts.push(item.agencies.join(", "));
      }
      if (item.commentsCloseOn) {
        facts.push("Comments close " + item.commentsCloseOn);
      }
      if (item.effectiveOn) {
        facts.push("Effective " + item.effectiveOn);
      }
      if (facts.length) {
        var factLine = document.createElement("p");
        factLine.className = "meta";
        factLine.textContent = facts.join(" · ");
        article.appendChild(factLine);
      }
      var regs = Civic.safeUrl(item.regulationsGovUrl);
      if (regs) {
        var regsLine = document.createElement("p");
        var regsLink = document.createElement("a");
        regsLink.href = regs;
        regsLink.target = "_blank";
        regsLink.rel = "noopener noreferrer";
        regsLink.textContent = "Regulations.gov";
        regsLine.appendChild(regsLink);
        article.appendChild(regsLine);
      }

      if (item.summary) {
        var summary = document.createElement("p");
        summary.textContent = item.summary;
        article.appendChild(summary);
      }
      list.appendChild(article);
    });
  }

  document.querySelector("#filters").addEventListener("submit", function (event) {
    event.preventDefault();
  });
  search.addEventListener("input", render);
  kind.addEventListener("change", function () {
    if (kind.value === "notice" && !notices) {
      Civic.loadFeed("data/federal-notices.json")
        .then(function (json) {
          notices = json && typeof json === "object" ? json : { items: [] };
          render();
        })
        .catch(function () {
          notices = { updated: null, items: [] };
          Civic.showMessage(list, "Notices could not be loaded.");
        });
      return;
    }
    render();
  });

  function applyFeed(json, partial) {
    data = json && typeof json === "object" ? json : { items: [] };
    meta.textContent = data.updated
      ? "Updated " + Civic.formatWhen(data.updated) + (partial ? ". Showing the newest records first." : ".")
      : "Not yet updated.";
    render();
  }

  Civic.loadFeed("data/federal-recent.json")
    .then(function (json) {
      applyFeed(json, true);
      return Civic.loadFeed("data/federal.json");
    })
    .then(function (json) {
      applyFeed(json, false);
    })
    .catch(function () {
      if (!data.items.length) {
        meta.textContent = "";
        Civic.showMessage(list, "Could not load federal data.");
      }
    });
})();
