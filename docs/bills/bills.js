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
