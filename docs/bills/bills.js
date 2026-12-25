(function () {
  var TAGS = {
    taxes: "Taxes",
    insurance: "Insurance",
    real_estate: "Real estate",
    lending: "Lending",
    small_business: "Small business",
    rights: "Rights",
  };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text != null) {
      node.textContent = text;
    }
    return node;
  }

  function sourceLink(url, label) {
    var href = window.Civic.safeUrl(url);
    if (!href) {
      return el("span", null, "Source link missing");
    }
    var anchor = document.createElement("a");
    anchor.href = href;
    anchor.textContent = label || "Source";
    return anchor;
  }

  function latestEvent(bill) {
    var timeline = bill.status_timeline || [];
    if (!timeline.length) {
      return null;
    }
    var best = timeline[0];
    for (var i = 1; i < timeline.length; i++) {
      if (String(timeline[i].date) >= String(best.date)) {
        best = timeline[i];
      }
    }
    return best;
  }

  function latest(bill) {
    var best = latestEvent(bill);
    if (!best) {
      return "No status is listed on this record.";
    }
    return best.date + " — " + best.event;
  }

  function featuredCount(count) {
    return count === 1 ? "Showing 1 featured bill" : "Showing " + count + " featured bills";
  }

  function jurisdictionBadge(bill) {
    return bill.jurisdiction === "fl" ? "FL SENATE" : "CONGRESS";
  }

  function haystack(bill) {
    var parts = [bill.title.text, bill.plain_summary.text, bill.id, bill.citation || ""];
    (bill.sponsors || []).forEach(function (sponsor) {
      parts.push(sponsor.name);
    });
    return parts.join(" ").toLowerCase();
  }

  function tagList(tags) {
    var list = el("ul", "tags");
    (tags || []).forEach(function (tag) {
      list.appendChild(el("li", null, TAGS[tag] || tag));
    });
    return list;
  }

  function claimList(items) {
    var list = el("ul");
    items.forEach(function (claim) {
      var row = el("li");
      row.appendChild(document.createTextNode(claim.text + " "));
      row.appendChild(sourceLink(claim.source_url));
      list.appendChild(row);
    });
    return list;
  }

  function card(bill, retrieved) {
    var article = el("article", "card briefing-card");
    var pills = el("div", "briefing-pills");
    pills.appendChild(el("span", "briefing-badge", jurisdictionBadge(bill)));
    if (bill.citation) {
      pills.appendChild(el("span", "briefing-id", bill.citation));
    }
    var best = latestEvent(bill);
    if (best && best.date) {
      var date = el("time", "briefing-date", best.date);
      date.setAttribute("datetime", best.date);
      pills.appendChild(date);
    }
    article.appendChild(pills);
    var heading = el("h2");
    var anchor = document.createElement("a");
    anchor.href = "bill.html?id=" + encodeURIComponent(bill.id);
    anchor.textContent = bill.title.text;
    heading.appendChild(anchor);
    article.appendChild(heading);
    if (best && best.event) {
      article.appendChild(el("p", "meta", best.event));
    }
    if (bill.impact_tags && bill.impact_tags.length) {
      article.appendChild(tagList(bill.impact_tags));
    }
    var foot = el("div", "briefing-foot");
    var source = el("p", "briefing-source");
    source.appendChild(sourceLink(bill.title.source_url, "Official record"));
    if (retrieved) {
      source.appendChild(document.createTextNode(" · Retrieved " + retrieved));
    }
    foot.appendChild(source);
    var report = document.createElement("a");
    report.className = "briefing-report";
    report.href = "../corrections.html";
    report.textContent = "Report an error";
    foot.appendChild(report);
    article.appendChild(foot);
    return article;
  }

  function indexCountLabel(start, end, total) {
    if (!total) {
      return "Showing 0 bills";
    }
    return "Showing " + start + "–" + end + " of " + total.toLocaleString("en-US") + " bills";
  }

  function indexCard(row) {
    var article = el("article", "card briefing-card bill-index-card");
    var pills = el("div", "briefing-pills");
    pills.appendChild(el("span", "briefing-badge", row.j === "fl" ? "FL SENATE" : "CONGRESS"));
    if (row.n) {
      pills.appendChild(el("span", "briefing-id", row.n));
    }
    if (row.c) {
      pills.appendChild(el("span", "briefing-id", row.c === "senate" ? "Senate" : "House"));
    }
    if (row.d) {
      var date = el("time", "briefing-date", row.d);
      date.setAttribute("datetime", row.d);
      pills.appendChild(date);
    }
    article.appendChild(pills);
    var heading = el("h2");
    heading.appendChild(sourceLink(row.u, row.t || row.n || "Bill"));
    article.appendChild(heading);
    article.appendChild(
      el(
        "p",
        "meta",
        (row.j === "fl" ? "Florida Senate" : "Congress.gov") +
          " · Latest action " +
          (row.d || "date not listed")
      )
    );
    return article;
  }

  function fillYears(rows) {
    var select = document.getElementById("index-year");
    if (!select) {
      return;
    }
    while (select.options.length > 1) {
      select.remove(1);
    }
    var years = [];
    var seen = {};
    rows.forEach(function (row) {
      if (row.y && !seen[row.y]) {
        seen[row.y] = true;
        years.push(row.y);
      }
    });
    years.sort().reverse();
    years.forEach(function (year) {
      var option = document.createElement("option");
      option.value = year;
      option.textContent = year;
      select.appendChild(option);
    });
  }

  var indexBound = false;
  var indexState = { rows: [], pageSize: 25, page: 1 };

  function renderIndex(payload) {
    var host = document.getElementById("bill-index");
    var countEl = document.getElementById("bill-index-count");
    var search = document.getElementById("index-search");
    var jurisdiction = document.getElementById("index-jurisdiction");
    var chamber = document.getElementById("index-chamber");
    var year = document.getElementById("index-year");
    var sort = document.getElementById("index-sort");
    var prev = document.getElementById("bill-prev");
    var next = document.getElementById("bill-next");
    var kpi = document.getElementById("kpi-congress-bills");
    if (!host) {
      return;
    }
    indexState.rows = payload && Array.isArray(payload.items) ? payload.items.slice() : [];
    indexState.pageSize = (payload && payload.pageSize) || 25;
    indexState.page = 1;
    if (kpi && payload && payload.congressCount) {
      kpi.textContent = Number(payload.congressCount).toLocaleString("en-US");
    }
    fillYears(indexState.rows);

    function filtered() {
      var query = ((search && search.value) || "").trim().toLowerCase();
      var place = (jurisdiction && jurisdiction.value) || "";
      var house = (chamber && chamber.value) || "";
      var yr = (year && year.value) || "";
      var key = (sort && sort.value) || "date";
      var matches = indexState.rows.filter(function (row) {
        if (place && row.j !== place) {
          return false;
        }
        if (house && row.c !== house) {
          return false;
        }
        if (yr && row.y !== yr) {
          return false;
        }
        if (query) {
          var hay = [row.t, row.n, row.id].join(" ").toLowerCase();
          if (hay.indexOf(query) === -1) {
            return false;
          }
        }
        return true;
      });
      matches.sort(function (a, b) {
        if (key === "number") {
          return String(a.n || "").localeCompare(String(b.n || ""), undefined, { numeric: true });
        }
        return String(b.d || "").localeCompare(String(a.d || ""));
      });
      return matches;
    }

    function draw() {
      var matches = filtered();
      var total = matches.length;
      var pages = Math.max(1, Math.ceil(total / indexState.pageSize));
      if (indexState.page > pages) {
        indexState.page = pages;
      }
      var start = total ? (indexState.page - 1) * indexState.pageSize + 1 : 0;
      var end = Math.min(indexState.page * indexState.pageSize, total);
      if (countEl) {
        countEl.textContent = indexCountLabel(start, end, total);
      }
      host.replaceChildren();
      matches.slice(start ? start - 1 : 0, end).forEach(function (row) {
        host.appendChild(indexCard(row));
      });
      if (!matches.length) {
        window.Civic.showMessage(host, "No bills match these filters.", function () {
          if (search) search.value = "";
          if (jurisdiction) jurisdiction.value = "";
          if (chamber) chamber.value = "";
          if (year) year.value = "";
          indexState.page = 1;
          draw();
        });
      }
      if (prev) {
        prev.disabled = indexState.page <= 1;
      }
      if (next) {
        next.disabled = indexState.page >= pages;
      }
    }

    var form = document.getElementById("bill-index-filters");
    if (!indexBound) {
      indexBound = true;
      if (form) {
        form.addEventListener("input", function () {
          indexState.page = 1;
          draw();
        });
        form.addEventListener("change", function () {
          indexState.page = 1;
          draw();
        });
        form.addEventListener("submit", function (event) {
          event.preventDefault();
        });
      }
      if (prev) {
        prev.addEventListener("click", function () {
          indexState.page = Math.max(1, indexState.page - 1);
          draw();
        });
      }
      if (next) {
        next.addEventListener("click", function () {
          indexState.page += 1;
          draw();
        });
      }
    }
    draw();
  }

  function renderList(items, retrieved) {
    var updated = document.getElementById("updated");
    var results = document.getElementById("results");
    var search = document.getElementById("bill-search");
    var jurisdiction = document.getElementById("bill-jurisdiction");
    var topic = document.getElementById("bill-topic");

    function draw() {
      var query = search.value.trim().toLowerCase();
      var place = jurisdiction.value;
      var named = topic.value;
      var matches = items.filter(function (bill) {
        if (place && bill.jurisdiction !== place) {
          return false;
        }
        if (named && (bill.impact_tags || []).indexOf(named) === -1) {
          return false;
        }
        if (query && haystack(bill).indexOf(query) === -1) {
          return false;
        }
        return true;
      });
      if (updated) {
        updated.textContent = featuredCount(matches.length);
      }
      results.replaceChildren();
      if (!matches.length) {
        window.Civic.showMessage(results, "No bills match these filters.", function () {
          search.value = "";
          jurisdiction.value = "";
          topic.value = "";
          draw();
        });
        return;
      }
      matches.forEach(function (bill) {
        results.appendChild(card(bill, retrieved));
      });
    }

    document.getElementById("bill-filters").addEventListener("input", draw);
    document.getElementById("bill-filters").addEventListener("change", draw);
    draw();
  }

  function section(title) {
    var block = el("section");
    block.appendChild(el("h2", null, title));
    return block;
  }

  function renderDetail(items) {
    var host = document.getElementById("bill");
    var params = new URLSearchParams(window.location.search);
    var id = params.get("id");
    if (!id) {
      window.Civic.showMessage(host, "Open a bill from the list.");
      return;
    }
    var bill = null;
    for (var i = 0; i < items.length; i++) {
      if (items[i].id === id) {
        bill = items[i];
        break;
      }
    }
    if (!bill) {
      window.Civic.showMessage(host, "That bill is not in the featured dossiers.");
      return;
    }
    document.title = (bill.citation || bill.id) + " · " + window.Civic.name;
    host.replaceChildren();
    host.appendChild(el("h1", null, bill.citation ? bill.citation + ": " + bill.title.text : bill.title.text));
    host.appendChild(el("p", "meta", latest(bill)));

    var summary = section("Plain-language summary");
    summary.appendChild(el("p", null, bill.plain_summary.text));
    summary.appendChild(sourceLink(bill.plain_summary.source_url));
    host.appendChild(summary);

    var impact = section("What this means for you");
    impact.appendChild(
      el(
        "p",
        "note",
        "These sentences repeat the sourced record. They are not advice about your taxes, benefits, or legal duties."
      )
    );
    impact.appendChild(el("h3", null, "Who is named"));
    impact.appendChild(claimList(bill.who_affected));
    impact.appendChild(el("h3", null, "What the record says changes"));
    impact.appendChild(claimList(bill.what_changes));
    if (bill.impact_tags && bill.impact_tags.length) {
      impact.appendChild(el("h3", null, "Topics named in the official title"));
      impact.appendChild(tagList(bill.impact_tags));
    }
    host.appendChild(impact);

    var fiscal = section("Fiscal note");
    if (!bill.fiscal) {
      fiscal.appendChild(el("p", null, "No dollar figure is attached to this record."));
    } else {
      var money = el("p");
      money.appendChild(document.createTextNode(bill.fiscal.amount_text + " "));
      money.appendChild(sourceLink(bill.fiscal.source_url));
      fiscal.appendChild(money);
    }
    host.appendChild(fiscal);

    var status = section("Status");
    var timeline = el("ol", "timeline");
    bill.status_timeline.forEach(function (item) {
      var row = el("li");
      var time = el("time", null, item.date);
      time.setAttribute("datetime", item.date);
      row.appendChild(time);
      row.appendChild(document.createTextNode(" " + item.event + " "));
      row.appendChild(sourceLink(item.source_url));
      timeline.appendChild(row);
    });
    status.appendChild(timeline);
    host.appendChild(status);

    var votes = section("Votes");
    if (!bill.votes.length) {
      votes.appendChild(el("p", null, "No vote tally is listed on this record."));
    } else {
      var voteList = el("ul");
      bill.votes.forEach(function (vote) {
        var row = el("li");
        var chamber = vote.chamber === "house" ? "House" : "Senate";
        row.appendChild(document.createTextNode(vote.date + " " + chamber + ": " + vote.result + " "));
        row.appendChild(sourceLink(vote.source_url));
        voteList.appendChild(row);
      });
      votes.appendChild(voteList);
    }
    host.appendChild(votes);

    var sponsors = section("Sponsors");
    if (!bill.sponsors.length) {
      sponsors.appendChild(el("p", null, "No sponsor is listed on this record."));
    } else {
      var names = el("ul");
      bill.sponsors.forEach(function (sponsor) {
        var row = el("li");
        row.appendChild(document.createTextNode(sponsor.name + " "));
        row.appendChild(sourceLink(sponsor.source_url));
        names.appendChild(row);
      });
      sponsors.appendChild(names);
    }
    host.appendChild(sponsors);

    var sources = section("Sources");
    var sourceList = el("ul");
    bill.sources.forEach(function (source) {
      var row = el("li");
      var href = window.Civic.safeUrl(source.url);
      if (href) {
        var anchor = document.createElement("a");
        anchor.href = href;
        anchor.textContent = source.label;
        row.appendChild(anchor);
      } else {
        row.appendChild(document.createTextNode(source.label));
      }
      row.appendChild(document.createTextNode(" Retrieved " + source.retrieved + "."));
      sourceList.appendChild(row);
    });
    sources.appendChild(sourceList);
    host.appendChild(sources);
  }

  function start() {
    var page = document.body.getAttribute("data-bills-page");
    var host = document.getElementById(page === "detail" ? "bill" : "results");
    window.Civic.loadFeed("bills.json")
      .then(function (feed) {
        var items = feed && Array.isArray(feed.items) ? feed.items : [];
        if (page === "detail") {
          renderDetail(items);
          return;
        }
        var retrieved = "";
        if (feed && feed.updated) {
          retrieved = /^\d{4}-\d{2}-\d{2}$/.test(feed.updated)
            ? window.Civic.formatWhen(feed.updated + "T12:00:00-05:00").replace(/, \d{1,2}:\d{2} [AP]M ET$/, "")
            : window.Civic.formatWhen(feed.updated);
        }
        renderList(items, retrieved);
        window.Civic.loadFeed("../data/bills-recent.json")
          .then(function (recent) {
            renderIndex(recent);
            return window.Civic.loadFeed("../data/bills-index.json");
          })
          .then(function (full) {
            if (full && Array.isArray(full.items) && full.items.length) {
              renderIndex(full);
            }
          })
          .catch(function () {
            /* First page stays pre-rendered if the index files are unavailable. */
          });
      })
      .catch(function () {
        window.Civic.showMessage(host, "The bill records did not load.");
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
