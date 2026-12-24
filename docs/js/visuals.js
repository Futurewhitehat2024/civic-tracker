(function () {
  var SVG = "http://www.w3.org/2000/svg";

  function text(el, value) {
    el.textContent = value == null ? "" : String(value);
  }

  function feedUrl(path) {
    return path;
  }

  function parseVote(summary) {
    if (!summary) {
      return null;
    }
    var house = summary.match(/yeas?\s+(\d+).*nays?\s+(\d+).*present\s+(\d+).*not voting\s+(\d+)/i);
    if (house) {
      return {
        yea: Number(house[1]),
        nay: Number(house[2]),
        present: Number(house[3]),
        notVoting: Number(house[4]),
      };
    }
    var senate = summary.match(/\((\d{1,3})\s*-\s*(\d{1,3})(?:,|\))/);
    if (senate) {
      return { yea: Number(senate[1]), nay: Number(senate[2]), present: 0, notVoting: 0, senate: true };
    }
    return null;
  }

  function voteFigure(totals) {
    var figure = document.createElement("figure");
    figure.className = "vote-split";
    var label = totals.senate
      ? "Published vote split " + totals.yea + " to " + totals.nay
      : "Yea " + totals.yea + ", nay " + totals.nay + ", present " + totals.present + ", not voting " + totals.notVoting;
    var svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 100 8");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", label);
    var parts = totals.senate
      ? [
          [totals.yea, "#1c1b19"],
          [totals.nay, "#5e5a54"],
        ]
      : [
          [totals.yea, "#1c1b19"],
          [totals.nay, "#5e5a54"],
          [totals.present, "#1d4a3c"],
          [totals.notVoting, "#6f6a62"],
        ];
    var sum = parts.reduce(function (acc, part) {
      return acc + part[0];
    }, 0) || 1;
    var x = 0;
    parts.forEach(function (part) {
      if (!part[0]) {
        return;
      }
      var width = (part[0] / sum) * 100;
      var rect = document.createElementNS(SVG, "rect");
      rect.setAttribute("x", String(x));
      rect.setAttribute("y", "0");
      rect.setAttribute("width", String(Math.max(width - 0.6, 0.4)));
      rect.setAttribute("height", "8");
      rect.setAttribute("fill", part[1]);
      svg.appendChild(rect);
      x += width;
    });
    var caption = document.createElement("figcaption");
    text(caption, label);
    figure.appendChild(svg);
    figure.appendChild(caption);
    return figure;
  }

  function enhanceVotes(root) {
    if (!root) {
      return;
    }
    var cards = root.querySelectorAll("article.card");
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      if (card.querySelector(".vote-split")) {
        continue;
      }
      var meta = card.querySelector(".meta");
      if (!meta || meta.textContent.indexOf("Vote") !== 0) {
        continue;
      }
      var summary = "";
      var paragraphs = card.querySelectorAll("p");
      for (var p = 0; p < paragraphs.length; p++) {
        if (!paragraphs[p].className) {
          summary = paragraphs[p].textContent;
        }
      }
      var totals = parseVote(summary);
      if (totals) {
        card.appendChild(voteFigure(totals));
      }
    }
  }

  function barChart(title, rows) {
    var figure = document.createElement("figure");
    figure.className = title.indexOf("rate") !== -1 || title.indexOf("Rate") !== -1 ? "rate-chart" : "freshness-chart";
    var caption = document.createElement("figcaption");
    text(caption, title);
    figure.appendChild(caption);
    var max = rows.reduce(function (acc, row) {
      return Math.max(acc, row.value);
    }, 0) || 1;
    rows.forEach(function (row) {
      var line = document.createElement("div");
      line.className = "bar-row";
      var name = document.createElement("span");
      name.className = "bar-name";
      text(name, row.name);
      var track = document.createElement("span");
      track.className = "bar-track";
      track.setAttribute("aria-hidden", "true");
      var fill = document.createElement("span");
      fill.className = "bar-fill";
      fill.style.width = (row.value > 0 ? (row.value / max) * 100 : 0) + "%";
      track.appendChild(fill);
      var value = document.createElement("span");
      value.className = "bar-value mono";
      text(value, row.label);
      line.appendChild(name);
      line.appendChild(track);
      line.appendChild(value);
      figure.appendChild(line);
    });
    return figure;
  }

  function renderRates(feed) {
    var items = Array.isArray(feed.items) ? feed.items : [];
    var rows = items
      .filter(function (item) {
        return item && item.amount != null && !Number.isNaN(Number(item.amount));
      })
      .map(function (item) {
        return {
          name: item.title || "Rate",
          value: Number(item.amount),
          label: item.amount + "% · " + (item.asOf || item.date || ""),
        };
      });
    if (!rows.length) {
      return;
    }
    var host = document.querySelector("#feed");
    if (!host || document.querySelector(".rate-chart")) {
      return;
    }
    host.parentNode.insertBefore(
      barChart("Published rates. Each bar is the rate the source printed for the date shown.", rows),
      host
    );
  }

  function sourceCount(item) {
    if (typeof item.recordCount === "number") {
      return item.recordCount;
    }
    if (typeof item.records === "number") {
      return item.records;
    }
    return null;
  }

  function renderStrip(feed) {
    var items = Array.isArray(feed.items) ? feed.items : [];
    var rows = items.filter(function (item) {
      return item && sourceCount(item) != null;
    });
    if (!rows.length || document.querySelector(".data-strip")) {
      return;
    }
    var section = document.createElement("section");
    section.className = "data-strip";
    section.setAttribute("aria-label", "Records on file");
    var heading = document.createElement("h2");
    text(heading, "Records on file");
    section.appendChild(heading);
    var list = document.createElement("ul");
    list.className = "kpi-grid";
    rows.forEach(function (item) {
      var li = document.createElement("li");
      var value = document.createElement("span");
      value.className = "kpi-value";
      text(value, sourceCount(item).toLocaleString("en-US"));
      var label = document.createElement("span");
      label.className = "kpi-label";
      text(label, item.name || item.id || "Source");
      var date = document.createElement("span");
      date.className = "kpi-date";
      text(date, item.latestRecordDate || "Date not listed");
      li.appendChild(value);
      li.appendChild(label);
      li.appendChild(date);
      list.appendChild(li);
    });
    section.appendChild(list);
    var note = document.createElement("p");
    note.className = "note";
    var when = feed.updated && window.Civic ? Civic.formatWhen(feed.updated) : feed.updated || "date not listed";
    text(note, "Counts and latest record dates come from the scraper status feed. Updated " + when + ".");
    section.appendChild(note);
    var main = document.querySelector("main");
    var anchor = main && main.querySelector("h1");
    if (anchor && anchor.nextSibling) {
      main.insertBefore(section, anchor.nextSibling);
    } else if (main) {
      main.appendChild(section);
    }
  }

  function renderFreshness(feed) {
    var items = Array.isArray(feed.items) ? feed.items : [];
    var rows = items
      .map(function (item) {
        var count = sourceCount(item);
        if (count == null) {
          return null;
        }
        return {
          name: item.name || item.id || "Source",
          value: count,
          label: String(count),
        };
      })
      .filter(Boolean);
    var host = document.querySelector("#feed");
    if (!rows.length || !host || document.querySelector(".freshness-chart")) {
      return;
    }
    host.parentNode.insertBefore(barChart("Records on file by source", rows), host);
  }

  function watchVotes() {
    var feed = document.querySelector("#feed");
    if (!feed || !document.querySelector("#kind")) {
      return;
    }
    enhanceVotes(feed);
    var observer = new MutationObserver(function () {
      enhanceVotes(feed);
    });
    observer.observe(feed, { childList: true });
  }

  function categoryLabel(item) {
    if (item.kind === "bill") {
      return "Bill";
    }
    if (item.kind === "vote") {
      return "Vote";
    }
    if (item.kind === "executive_order") {
      return "Executive Order";
    }
    if (item.kind === "federal_register") {
      return item.documentType || "Federal Register";
    }
    return item.kind || "Record";
  }

  function renderLatest(feed) {
    var list = document.querySelector("#latest-list");
    if (!list) {
      return;
    }
    var items = Array.isArray(feed.items) ? feed.items.slice() : [];
    items.sort(function (a, b) {
      return String(b.date || "").localeCompare(String(a.date || ""));
    });
    list.replaceChildren();
    items.slice(0, 8).forEach(function (item) {
      var row = document.createElement("li");
      row.className = "wire-item";
      var when = document.createElement("time");
      when.dateTime = item.date || "";
      text(when, item.date || "Date not listed");
      var pill = document.createElement("span");
      pill.className = "pill";
      text(pill, categoryLabel(item));
      var link = document.createElement("a");
      link.href = "r/" + item.kind + "/" + item.id + ".html";
      text(link, item.title || "Record");
      var source = document.createElement("span");
      source.className = "wire-source";
      text(source, item.source || "");
      row.appendChild(when);
      row.appendChild(pill);
      row.appendChild(link);
      row.appendChild(source);
      list.appendChild(row);
    });
  }

  function load(path) {
    if (!window.Civic || typeof Civic.loadFeed !== "function") {
      return null;
    }
    return Civic.loadFeed(path);
  }

  window.GWVisuals = { parseVote: parseVote };

  var page = document.body && document.body.getAttribute("data-page-title");
  if (page === "Federal actions") {
    watchVotes();
  }
  if (page === "Home" && document.querySelector("#latest-list")) {
    var statusFeed = load("data/status.json");
    if (statusFeed) {
      statusFeed.then(renderStrip).catch(function () {});
    }
    var federalFeed = load("data/federal.json");
    if (federalFeed) {
      federalFeed.then(renderLatest).catch(function () {});
    }
  }
  if (page === "Status") {
    var freshness = load("data/status.json");
    if (freshness) {
      freshness.then(renderFreshness).catch(function () {});
    }
  }
  if (page === "Interest rates") {
    var flags = window.GW_FLAGS || {};
    if (flags["money.rates"] === true) {
      var rates = load(document.body.getAttribute("data-feed") || feedUrl("../data/rates.json"));
      if (rates) {
        rates.then(renderRates).catch(function () {});
      }
    }
  }
})();
