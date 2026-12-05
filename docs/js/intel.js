(function () {
  var main = document.getElementById("intel-main");
  if (!main) {
    return;
  }
  var flags = window.GW_FLAGS || {};
  if (flags.intelProducts !== true) {
    main.hidden = true;
    main.replaceChildren();
    return;
  }

  var root = main.getAttribute("data-intel-root") || "../data/intel";
  var page = main.getAttribute("data-intel-page");
  var views = {
    "brief-archive": renderArchive,
    brief: renderBrief,
    digest: renderDigest,
    context: renderContext,
    ledger: renderLedger,
    methodology: renderMethodology,
    bills: renderBills,
    trade: renderTrade,
    topics: renderTopics,
    orders: renderOrders,
    reports: renderReports,
  };
  var view = views[page];
  main.hidden = false;
  main.replaceChildren();
  appendSubnav(main);
  if (!view) {
    showStatus(main, "This page has no view.");
    return;
  }
  view(main).catch(function () {
    showStatus(main, "The file could not be loaded.");
  });

  function renderArchive(host) {
    return getJSON("/brief_index.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, "Briefs");
      note(host, "Daily and weekly briefs. Each section is labeled.");
      var list = document.createElement("ul");
      list.className = "link-list";
      (data.items || []).forEach(function (item) {
        var li = document.createElement("li");
        var link = document.createElement("a");
        link.href = "brief.html?id=" + encodeURIComponent(item.id);
        link.textContent = item.title || item.id;
        li.appendChild(link);
        var meta = document.createElement("span");
        meta.className = "meta";
        meta.textContent = " (" + item.edition + ", " + item.as_of + ")";
        li.appendChild(meta);
        list.appendChild(li);
      });
      host.appendChild(list);
      var feed = document.createElement("p");
      var feedLink = document.createElement("a");
      feedLink.href = "feed.xml";
      feedLink.textContent = "RSS";
      feed.appendChild(feedLink);
      host.appendChild(feed);
      advice(host);
    });
  }

  function renderBrief(host) {
    var id = new URLSearchParams(window.location.search).get("id");
    return getJSON("/briefs.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      var brief = (data.items || []).filter(function (item) {
        return item.id === id;
      })[0];
      if (!brief) {
        return showStatus(host, "No brief with that date is in this file.");
      }
      heading(host, brief.title);
      note(host, brief.as_of);
      note(host, brief.ai_label);
      (brief.sections || []).forEach(function (section) {
        var block = document.createElement("section");
        var h = document.createElement("h2");
        h.appendChild(tag(section.label));
        h.appendChild(document.createTextNode(section.heading));
        block.appendChild(h);
        appendBody(block, section.body || "");
        host.appendChild(block);
      });
      advice(host);
    });
  }

  function renderDigest(host) {
    return getJSON("/digests.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, "What changed");
      note(host, "Federal items since the previous pull. Stock-trade filings are not listed.");
      (data.items || []).forEach(function (digest) {
        var block = document.createElement("section");
        var h = document.createElement("h2");
        h.textContent = digest.id + " (" + digest.as_of + ")";
        block.appendChild(h);
        var state = document.createElement("p");
        state.appendChild(tag("fact"));
        state.appendChild(
          document.createTextNode(
            digest.feed_ok ? "The feed reported no error." : "The feed reported an error."
          )
        );
        block.appendChild(state);
        appendLabeled(block, digest.changes);
        appendLabeled(block, digest.inferences);
        host.appendChild(block);
      });
      advice(host);
    });
  }

  function renderContext(host) {
    return getJSON("/world_context.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, "World context");
      (data.cards || []).forEach(function (card) {
        var block = document.createElement("article");
        block.className = "card";
        var h = document.createElement("h2");
        h.appendChild(tag("context"));
        h.appendChild(document.createTextNode(card.title || "Context"));
        block.appendChild(h);
        note(block, card.as_of || "");
        appendBody(block, card.body || "");
        note(block, card.disclaimer || "");
        host.appendChild(block);
      });
      if (!(data.cards || []).length) {
        showStatus(host, "No records in this file.");
      }
    });
  }

  function renderLedger(host) {
    return getJSON("/ledger.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, "Forecast ledger");
      note(host, "As of " + data.as_of + ".");
      note(
        host,
        "The first saved probability is the one that is scored. The Auditor's grade is the official grade."
      );
      var form = document.createElement("form");
      form.className = "filters cols-2";
      var status = labeledSelect(form, "Status", "status", ["", "open", "YES", "NO", "void"]);
      var categories = [""].concat(
        (data.items || [])
          .map(function (item) {
            return item.category;
          })
          .filter(function (value, index, all) {
            return value && all.indexOf(value) === index;
          })
      );
      var category = labeledSelect(form, "Category", "category", categories);
      var searchLabel = document.createElement("label");
      searchLabel.textContent = "Search";
      var search = document.createElement("input");
      search.type = "search";
      searchLabel.appendChild(search);
      form.appendChild(searchLabel);
      host.appendChild(form);
      var list = document.createElement("div");
      host.appendChild(list);
      function draw() {
        var query = search.value.trim().toLowerCase();
        list.replaceChildren();
        (data.items || []).forEach(function (item) {
          if (status.value && item.verdict !== status.value) {
            return;
          }
          if (category.value && item.category !== category.value) {
            return;
          }
          var haystack = (item.claim + " " + item.audit_id).toLowerCase();
          if (query && haystack.indexOf(query) === -1) {
            return;
          }
          list.appendChild(forecastCard(item));
        });
      }
      form.addEventListener("input", draw);
      form.addEventListener("change", draw);
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        draw();
      });
      draw();
      advice(host);
    });
  }

  function renderMethodology(host) {
    return getJSON("/methodology.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, data.title || "How a forecast is scored");
      (data.paragraphs || []).forEach(function (paragraph) {
        var p = document.createElement("p");
        p.appendChild(tag(paragraph.label || "fact"));
        p.appendChild(document.createTextNode(paragraph.text || ""));
        host.appendChild(p);
      });
      var link = document.createElement("p");
      var anchor = document.createElement("a");
      anchor.href = "index.html";
      anchor.textContent = "Open the ledger";
      link.appendChild(anchor);
      host.appendChild(link);
      advice(host);
    });
  }

  function renderBills(host) {
    var selected = new URLSearchParams(window.location.search).get("bill");
    return getJSON("/bill_watch.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, selected ? selected : "Named bills");
      note(host, "Close vote: " + data.close_vote_rule + ". Cloture is taken from the official question.");
      var bills = data.bills || [];
      if (selected) {
        bills = bills.filter(function (bill) {
          return bill.bill === selected;
        });
      }
      if (!bills.length) {
        return showStatus(host, "No records in this file.");
      }
      bills.forEach(function (bill) {
        var block = document.createElement("article");
        block.className = "card";
        var h = document.createElement("h2");
        if (selected) {
          h.textContent = bill.bill;
        } else {
          var link = document.createElement("a");
          link.href = "bill.html?bill=" + encodeURIComponent(bill.bill);
          link.textContent = bill.bill;
          h.appendChild(link);
        }
        block.appendChild(h);
        if (bill.title) {
          note(block, bill.title);
        }
        if (bill.official_url) {
          var source = document.createElement("p");
          var anchor = document.createElement("a");
          anchor.href = bill.official_url;
          anchor.textContent = "Official record";
          source.appendChild(anchor);
          if (bill.official_date) {
            source.appendChild(document.createTextNode(" · " + bill.official_date));
          }
          block.appendChild(source);
        }
        if (bill.official_status) {
          var status = document.createElement("p");
          status.appendChild(tag("fact"));
          status.appendChild(document.createTextNode(bill.official_status));
          block.appendChild(status);
        }
        var flagsLine = document.createElement("p");
        flagsLine.textContent =
          (bill.cloture ? "Cloture vote on this bill. " : "No cloture vote on this bill in the feed. ") +
          (bill.close_vote ? "Close vote on this bill." : "No close vote on this bill in the feed.");
        block.appendChild(flagsLine);
        (bill.forecasts || []).forEach(function (item) {
          block.appendChild(forecastCard(item));
        });
        host.appendChild(block);
      });
      advice(host);
    });
  }

  function renderTrade(host) {
    return getJSON("/trade_watch.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, "Tariffs, sanctions, and trade orders");
      note(host, data.scope || "");
      (data.items || []).forEach(function (item) {
        var row = document.createElement("p");
        row.appendChild(tag("fact"));
        if (item.url) {
          var link = document.createElement("a");
          link.href = item.url;
          link.textContent = item.title || item.identifier;
          row.appendChild(link);
        } else {
          row.appendChild(document.createTextNode(item.title || ""));
        }
        row.appendChild(document.createTextNode(" · " + (item.date || "")));
        host.appendChild(row);
      });
      (data.forecasts || []).forEach(function (item) {
        host.appendChild(forecastCard(item));
      });
      advice(host);
    });
  }

  function renderTopics(host) {
    return getJSON("/topics.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, "Topics");
      (data.topics || []).forEach(function (topic) {
        var block = document.createElement("section");
        var h = document.createElement("h2");
        h.textContent = topic.title;
        block.appendChild(h);
        note(block, topic.framing || "");
        (topic.entries || []).forEach(function (entry) {
          var p = document.createElement("p");
          p.appendChild(tag(entry.label || "fact"));
          if (entry.url) {
            var link = document.createElement("a");
            link.href = entry.url;
            link.textContent = entry.text;
            p.appendChild(link);
          } else {
            p.appendChild(document.createTextNode(entry.text || ""));
          }
          block.appendChild(p);
        });
        host.appendChild(block);
      });
      advice(host);
    });
  }

  function renderOrders(host) {
    return getJSON("/eo_tracker.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No records in this file.");
      }
      heading(host, "Executive orders");
      note(host, data.gap_rule || "");
      (data.orders || []).forEach(function (order) {
        var block = document.createElement("article");
        block.className = "card";
        var h = document.createElement("h2");
        h.appendChild(tag("fact"));
        h.appendChild(document.createTextNode((order.identifier || "") + " " + (order.title || "")));
        block.appendChild(h);
        if (order.url) {
          var p = document.createElement("p");
          var link = document.createElement("a");
          link.href = order.url;
          link.textContent = "Official record";
          p.appendChild(link);
          p.appendChild(document.createTextNode(" · " + (order.date || "")));
          block.appendChild(p);
        }
        if (order.status === "no_later_official_item_found") {
          note(block, "No later official item found in this feed.");
        }
        (order.later_items || []).forEach(function (item) {
          var row = document.createElement("p");
          row.textContent = (item.date || "") + " " + (item.title || "");
          block.appendChild(row);
        });
        host.appendChild(block);
      });
      advice(host);
    });
  }

  function renderReports(host) {
    return getJSON("/monthly_reports.json").then(function (data) {
      if (blocked(data)) {
        return showStatus(host, "No report is in this import.");
      }
      heading(host, "Monthly reports");
      var reports = data.reports || [];
      if (!reports.length) {
        return showStatus(host, "No report is in this import.");
      }
      reports.forEach(function (report) {
        var block = document.createElement("article");
        var h = document.createElement("h2");
        h.textContent = report.title || report.id;
        block.appendChild(h);
        note(block, report.as_of || "");
        appendBody(block, report.body || "");
        host.appendChild(block);
      });
      advice(host);
    });
  }

  function forecastCard(item) {
    var card = document.createElement("article");
    card.className = "card";
    card.id = item.audit_id || "";
    var h = document.createElement("h3");
    h.appendChild(tag("forecast"));
    h.appendChild(document.createTextNode((item.audit_id || "") + " · " + percent(item.probability)));
    card.appendChild(h);
    var claim = document.createElement("p");
    claim.textContent = item.claim || "";
    card.appendChild(claim);
    var meta = document.createElement("p");
    meta.className = "meta";
    meta.textContent =
      "Auditor grade: " +
      (item.verdict || "") +
      (item.resolve_by ? ". Resolve by " + item.resolve_by + "." : "");
    card.appendChild(meta);
    if (item.disagreement) {
      note(card, "The Forecaster's self-grade differs. The Auditor's grade is official.");
    }
    (item.revisions || []).forEach(function (revision) {
      note(card, "Later view, not scored: " + percent(revision.probability) + " on " + revision.at + ".");
    });
    if (item.evidence_url) {
      var linkRow = document.createElement("p");
      var link = document.createElement("a");
      link.href = item.evidence_url;
      link.textContent = "Evidence";
      linkRow.appendChild(link);
      card.appendChild(linkRow);
    }
    return card;
  }

  function appendLabeled(host, rows) {
    (rows || []).forEach(function (row) {
      var p = document.createElement("p");
      p.appendChild(tag(row.label || "fact"));
      p.appendChild(document.createTextNode(row.text || ""));
      host.appendChild(p);
    });
  }

  function appendSubnav(host) {
    var nav = document.createElement("nav");
    nav.className = "intel-nav";
    nav.setAttribute("aria-label", "Intel");
    var links = [
      ["../briefs/index.html", "Briefs"],
      ["../briefs/digest.html", "What changed"],
      ["../briefs/context.html", "Context"],
      ["../forecasts/index.html", "Forecasts"],
      ["../forecasts/methodology.html", "Methodology"],
      ["../forecasts/bill.html", "Bills"],
      ["../watch/trade.html", "Trade orders"],
      ["../watch/topics.html", "Topics"],
      ["../eo/index.html", "Executive orders"],
      ["../reports/index.html", "Reports"],
    ];
    links.forEach(function (pair) {
      var link = document.createElement("a");
      link.href = pair[0];
      link.textContent = pair[1];
      nav.appendChild(link);
    });
    host.appendChild(nav);
  }

  function appendBody(host, text) {
    var lines = String(text).split("\n");
    var index = 0;
    while (index < lines.length) {
      if (lines[index].trim().charAt(0) === "|") {
        var block = [];
        while (index < lines.length && lines[index].trim().charAt(0) === "|") {
          block.push(lines[index]);
          index += 1;
        }
        host.appendChild(renderTable(block));
      } else if (lines[index].trim()) {
        var p = document.createElement("p");
        p.textContent = lines[index].replace(/^[-*] /, "").replace(/\*\*/g, "");
        host.appendChild(p);
        index += 1;
      } else {
        index += 1;
      }
    }
  }

  function renderTable(lines) {
    var tableEl = document.createElement("table");
    var caption = document.createElement("caption");
    caption.textContent = "Forecasts in this section";
    tableEl.appendChild(caption);
    var body = document.createElement("tbody");
    lines.forEach(function (line, rowIndex) {
      var cells = line
        .trim()
        .replace(/^\|/, "")
        .replace(/\|$/, "")
        .split("|")
        .map(function (cell) {
          return cell.trim();
        });
      if (cells.every(function (cell) {
        return /^:?-+:?$/.test(cell);
      })) {
        return;
      }
      var row = document.createElement("tr");
      cells.forEach(function (cell) {
        var node = document.createElement(rowIndex === 0 ? "th" : "td");
        if (rowIndex === 0) {
          node.scope = "col";
        }
        node.textContent = cell.replace(/\*\*/g, "");
        row.appendChild(node);
      });
      body.appendChild(row);
    });
    tableEl.appendChild(body);
    var wrap = document.createElement("div");
    wrap.className = "table-scroll";
    wrap.appendChild(tableEl);
    return wrap;
  }

  function labeledSelect(form, labelText, name, values) {
    var label = document.createElement("label");
    label.textContent = labelText;
    var select = document.createElement("select");
    select.name = name;
    values.forEach(function (value) {
      var option = document.createElement("option");
      option.value = value;
      option.textContent = value || "All";
      select.appendChild(option);
    });
    label.appendChild(select);
    form.appendChild(label);
    return select;
  }

  function heading(host, text) {
    var h = document.createElement("h1");
    h.textContent = text;
    host.appendChild(h);
  }

  function note(host, text) {
    if (!text) {
      return;
    }
    var p = document.createElement("p");
    p.className = "note";
    p.textContent = text;
    host.appendChild(p);
  }

  function advice(host) {
    var p = document.createElement("p");
    p.className = "advice";
    p.textContent =
      "Not legal or financial advice. Not an instruction to buy, sell, or bet. Not a government record.";
    host.appendChild(p);
  }

  function tag(label) {
    var span = document.createElement("span");
    span.className = "tag tag-" + (label || "fact");
    span.textContent = labelName(label);
    return span;
  }

  function labelName(label) {
    var names = {
      fact: "Fact",
      inference: "Inference",
      forecast: "Forecast",
      context: "Context",
      auditor: "Auditor",
      summary: "Summary",
      source_status: "Source",
    };
    return names[label] || "Note";
  }

  function showStatus(host, text) {
    var p = document.createElement("p");
    p.className = "empty";
    p.setAttribute("role", "status");
    p.textContent = text;
    host.appendChild(p);
  }

  function blocked(data) {
    return !data || data.published === false;
  }

  function percent(value) {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    var scaled = Math.round(Number(value) * 1000) / 10;
    return String(scaled).replace(/\.0$/, "") + "%";
  }

  function getJSON(path) {
    var civic = window.Civic;
    if (civic && civic.loadFeed) {
      return civic.loadFeed(root + path);
    }
    return fetch(root + path, { cache: "no-cache" }).then(function (response) {
      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }
      return response.json();
    });
  }
})();
