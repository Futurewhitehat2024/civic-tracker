(function () {
  var list = document.querySelector("#feed");
  var search = document.querySelector("#q");
  var kind = document.querySelector("#kind");
  var meta = document.querySelector("#updated");
  var data = { updated: null, items: [] };
  var notices = null;
  var archiveLoaded = false;
  var archiveLoading = false;
  var collectorNote = "";

  var kindLabels = {
    bill: "BILL",
    vote: "VOTE",
    executive_order: "EXECUTIVE ORDER",
    federal_register: "RULE",
  };

  function typeBadge(item) {
    var doc = String(item.documentType || "").trim();
    if (doc) {
      return doc.toUpperCase();
    }
    return kindLabels[item.kind] || String(item.kind || "RECORD").replace(/_/g, " ").toUpperCase();
  }

  function uniqueBits(values) {
    var seen = {};
    return values.filter(function (value) {
      var text = String(value || "").trim();
      if (!text) {
        return false;
      }
      var key = text.toLowerCase();
      if (seen[key]) {
        return false;
      }
      seen[key] = true;
      return true;
    });
  }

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
      article.className = "card briefing-card";

      var pills = document.createElement("div");
      pills.className = "briefing-pills";
      var badge = document.createElement("span");
      badge.className = "briefing-badge";
      badge.textContent = typeBadge(item);
      pills.appendChild(badge);
      uniqueBits([item.identifier, item.chamber]).forEach(function (bit) {
        var chip = document.createElement("span");
        chip.className = "briefing-id";
        chip.textContent = bit;
        pills.appendChild(chip);
      });
      if (item.date) {
        var date = document.createElement("time");
        date.className = "briefing-date";
        date.setAttribute("datetime", item.date);
        date.textContent = item.date;
        pills.appendChild(date);
      }
      article.appendChild(pills);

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
        summary.className = "briefing-summary";
        summary.textContent = item.summary;
        article.appendChild(summary);
      }

      var foot = document.createElement("div");
      foot.className = "briefing-foot";
      var cite = document.createElement("p");
      cite.className = "briefing-source";
      cite.setAttribute("data-disclosure", "d2");
      var retrieved = collectorNote || (source.updated ? Civic.formatWhen(source.updated) : "the latest collector run");
      cite.textContent =
        (item.source || "Official source") + " · Retrieved " + retrieved;
      foot.appendChild(cite);
      var reportLink = document.createElement("a");
      reportLink.className = "briefing-report";
      reportLink.href = "corrections.html";
      reportLink.textContent = "Report an error";
      foot.appendChild(reportLink);
      article.appendChild(foot);
      list.appendChild(article);
    });
  }

  document.querySelector("#filters").addEventListener("submit", function (event) {
    event.preventDefault();
  });
  function needsArchive() {
    return Boolean((search && search.value.trim()) || (kind && kind.value && kind.value !== "notice"));
  }

  function loadArchive() {
    if (archiveLoaded || archiveLoading) {
      return Promise.resolve();
    }
    archiveLoading = true;
    if (meta) {
      meta.textContent = (collectorNote || "Collector run") + ". Loading the full archive.";
    }
    return Civic.loadFeed("data/federal.json")
      .then(function (json) {
        archiveLoaded = true;
        archiveLoading = false;
        applyFeed(json, false);
      })
      .catch(function () {
        archiveLoading = false;
        if (meta) {
          meta.textContent = (collectorNote || "Collector run") + ". The full archive could not be loaded.";
        }
      });
  }

  search.addEventListener("input", function () {
    if (needsArchive()) {
      loadArchive().then(render);
      return;
    }
    render();
  });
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
    if (needsArchive()) {
      loadArchive().then(render);
      return;
    }
    render();
  });
  var archiveBtn = document.querySelector("#load-archive");
  if (archiveBtn) {
    archiveBtn.addEventListener("click", function () {
      loadArchive();
    });
  }

  function applyFeed(json, partial) {
    data = json && typeof json === "object" ? json : { items: [] };
    meta.textContent =
      (collectorNote || "Collector run") +
      (partial ? ". Showing the newest records first." : ". Full archive loaded.");
    if (archiveBtn) {
      archiveBtn.hidden = !partial;
    }
    render();
  }

  Civic.loadStatus()
    .then(function (status) {
      collectorNote = Civic.collectorStamp(status);
      return Civic.loadFeed("data/federal-recent.json");
    })
    .then(function (json) {
      applyFeed(json, true);
    })
    .catch(function () {
      if (!data.items.length) {
        meta.textContent = "";
        Civic.showMessage(list, "Could not load federal data.");
      }
    });
})();
