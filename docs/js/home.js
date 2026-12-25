(function () {
  var SVG = "http://www.w3.org/2000/svg";
  var feeds = {
    status: null,
    federal: null,
    awards: null,
    deadlines: null,
    counties: null,
    bills: null,
    coverage: null,
    activity: null,
  };

  function $(sel, root) {
    return (root || document).querySelector(sel);
  }

  function $all(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  function text(el, value) {
    if (el) {
      el.textContent = value == null ? "" : String(value);
    }
  }

  function fmt(n) {
    return Number(n || 0).toLocaleString("en-US");
  }

  function load(path) {
    return Civic.loadFeed(path).catch(function () {
      return null;
    });
  }

  function recordHref(item) {
    if (!item || !item.kind || !item.id) {
      return "r/index.html";
    }
    return "r/" + item.kind + "/" + item.id + ".html";
  }

  function kindFilter(item) {
    if (!item) {
      return "all";
    }
    if (item.kind === "federal_register") {
      return "rules";
    }
    if (item.kind === "bill" || item.kind === "vote") {
      return "bills";
    }
    if (item.source === "USAspending" || item.kind === "award" || item.kind === "grant") {
      return "contracts";
    }
    if (item.jurisdiction === "fl" || (item.jurisdiction && item.jurisdiction.state === "FL")) {
      return "county";
    }
    return "all";
  }

  function sourceClass(item) {
    if (!item) {
      return "";
    }
    if (item.kind === "federal_register") {
      return "fr";
    }
    if (item.source === "USAspending") {
      return "sam";
    }
    if (item.jurisdiction === "fl") {
      return "fl";
    }
    return "";
  }

  function daysAgo(n) {
    var out = [];
    var now = new Date();
    for (var i = n - 1; i >= 0; i--) {
      var d = new Date(now.getTime() - i * 86400000);
      out.push(d.toISOString().slice(0, 10));
    }
    return out;
  }

  function countByDate(items, dates, pred) {
    var map = {};
    dates.forEach(function (d) {
      map[d] = 0;
    });
    (items || []).forEach(function (item) {
      if (pred && !pred(item)) {
        return;
      }
      var day = String(item.date || "").slice(0, 10);
      if (map[day] != null) {
        map[day] += 1;
      }
    });
    return dates.map(function (d) {
      return map[d];
    });
  }

  function spark(svg, values, color) {
    if (!svg || !values.length) {
      return;
    }
    var w = 108;
    var h = 34;
    var mn = Math.min.apply(null, values);
    var mx = Math.max.apply(null, values);
    var pts = values.map(function (y, i) {
      return [i * ((w - 4) / Math.max(values.length - 1, 1)) + 2, h - 3 - ((y - mn) / (mx - mn || 1)) * (h - 8)];
    });
    var d = "M" + pts[0][0].toFixed(1) + "," + pts[0][1].toFixed(1);
    for (var i = 1; i < pts.length; i++) {
      d += "L" + pts[i][0].toFixed(1) + "," + pts[i][1].toFixed(1);
    }
    svg.setAttribute("viewBox", "0 0 " + w + " " + h);
    svg.innerHTML =
      '<path d="' +
      d +
      "L" +
      (w - 2) +
      "," +
      h +
      " L2," +
      h +
      'Z" fill="' +
      color +
      '" opacity=".10"/><path d="' +
      d +
      '" fill="none" stroke="' +
      color +
      '" stroke-width="1.6" stroke-linecap="round"/>';
  }

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  var range = 30;

  function activityDays() {
    var days = (feeds.activity && feeds.activity.days) || [];
    if (!days.length) {
      return [];
    }
    return days.slice(Math.max(0, days.length - range));
  }

  function drawChart() {
    var host = $("#chart");
    if (!host) {
      return;
    }
    var days = activityDays();
    if (!days.length) {
      return;
    }
    var n = days.length;
    var W = 600;
    var H = 214;
    var L = 40;
    var R = 16;
    var T = 14;
    var B = 36;
    var totals = days.map(function (day) {
      return Number(day.rules || 0) + Number(day.bills || 0) + Number(day.meetings || 0);
    });
    var mx = Math.max.apply(null, totals.concat([4]));
    mx = Math.ceil(mx / 4) * 4 || 4;
    function X(i) {
      return L + ((i + 0.5) * (W - L - R)) / Math.max(n, 1);
    }
    function Y(v) {
      return T + (1 - v / mx) * (H - T - B);
    }
    function tickLabel(iso) {
      var parsed = new Date(String(iso) + "T12:00:00");
      if (Number.isNaN(parsed.getTime())) {
        return String(iso).slice(5);
      }
      return parsed.toLocaleDateString("en-US", { month: "short", day: "numeric" });
    }
    var tickIdx = [0, Math.floor((n - 1) / 2), n - 1];
    var ticks = "";
    tickIdx.forEach(function (idx, order) {
      var anchor = order === 0 ? "start" : order === 2 ? "end" : "middle";
      ticks +=
        '<text class="chart-tick" x="' +
        X(idx).toFixed(1) +
        '" y="' +
        (H - 12) +
        '" text-anchor="' +
        anchor +
        '" font-size="10" fill="' +
        cssVar("--faint") +
        '">' +
        tickLabel(days[idx].date) +
        "</text>";
    });
    var grid = "";
    for (var k = 0; k <= 4; k++) {
      var v = (mx * k) / 4;
      var y = Y(v);
      grid +=
        '<line x1="' +
        L +
        '" x2="' +
        (W - R) +
        '" y1="' +
        y +
        '" y2="' +
        y +
        '" stroke="' +
        cssVar("--line") +
        '" stroke-opacity="0.85"/><text x="' +
        (L - 8) +
        '" y="' +
        (y + 3.5) +
        '" text-anchor="end" font-size="10" fill="' +
        cssVar("--faint") +
        '">' +
        Math.round(v) +
        "</text>";
    }
    var groupW = Math.max(4, ((W - L - R) / Math.max(n, 1)) * 0.72);
    var barW = Math.max(1.4, groupW / 3.4);
    var bars = "";
    days.forEach(function (day, i) {
      var series = [
        [Number(day.rules || 0), cssVar("--cobalt"), "Federal rules"],
        [Number(day.bills || 0), cssVar("--emerald"), "Congress.gov bills"],
        [Number(day.meetings || 0), cssVar("--amber"), "County agendas"],
      ];
      series.forEach(function (row, s) {
        var value = row[0];
        var x = X(i) - groupW / 2 + s * (barW + 1);
        var y = Y(value);
        var h = Math.max(0, Y(0) - y);
        bars +=
          '<rect class="chart-bar" x="' +
          x.toFixed(1) +
          '" y="' +
          y.toFixed(1) +
          '" width="' +
          barW.toFixed(1) +
          '" height="' +
          Math.max(h, value ? 1.5 : 0).toFixed(1) +
          '" fill="' +
          row[1] +
          '" data-date="' +
          tickLabel(day.date) +
          '" data-series="' +
          row[2] +
          '" data-value="' +
          value +
          '"><title>' +
          tickLabel(day.date) +
          ": " +
          value +
          " " +
          row[2] +
          "</title></rect>";
      });
    });
    host.innerHTML =
      '<svg viewBox="0 0 ' +
      W +
      " " +
      H +
      '" role="img" aria-label="Daily published federal rules, bills, and county agendas by official record date for the last ' +
      range +
      ' days">' +
      grid +
      bars +
      ticks +
      "</svg>";
    bindChartTips(host);
    var ruleTotal = 0;
    var billTotal = 0;
    var meetingTotal = 0;
    days.forEach(function (day) {
      ruleTotal += Number(day.rules || 0);
      billTotal += Number(day.bills || 0);
      meetingTotal += Number(day.meetings || 0);
    });
    text($("#sFed"), fmt(ruleTotal));
    text($("#sFl"), fmt(billTotal));
    text($("#sSam"), fmt(meetingTotal));
    text($("#tfLabel"), "LAST " + range + " DAYS");
    text(
      $("#chart-caption"),
      (feeds.activity && feeds.activity.caption) ||
        "Daily published federal rules, bills, and county agendas by official record date"
    );
  }

  function bindChartTips(host) {
    var tip = $("#chart-tooltip");
    var card = host.closest(".brief-chart") || host.parentNode;
    if (!tip || !card) {
      return;
    }
    function hide() {
      tip.hidden = true;
    }
    function show(bar, event) {
      var date = bar.getAttribute("data-date") || "";
      var series = bar.getAttribute("data-series") || "";
      var value = bar.getAttribute("data-value") || "0";
      tip.hidden = false;
      tip.textContent = date + " · " + series + " · " + fmt(value);
      var box = card.getBoundingClientRect();
      var x = (event.clientX || box.left) - box.left + 12;
      var y = (event.clientY || box.top) - box.top - 36;
      var maxX = Math.max(8, box.width - tip.offsetWidth - 8);
      tip.style.left = Math.min(Math.max(8, x), maxX) + "px";
      tip.style.top = Math.max(8, y) + "px";
    }
    $all(".chart-bar", host).forEach(function (bar) {
      bar.addEventListener("pointerenter", function (event) {
        show(bar, event);
      });
      bar.addEventListener("pointermove", function (event) {
        show(bar, event);
      });
      bar.addEventListener("pointerleave", hide);
    });
    host.addEventListener("pointerleave", hide);
  }

  function statusCount(id) {
    var items = (feeds.status && feeds.status.items) || [];
    for (var i = 0; i < items.length; i++) {
      if (items[i].id === id) {
        return items[i].recordCount != null ? items[i].recordCount : items[i].records;
      }
    }
    return 0;
  }

  function fillCounts() {
    var bills = statusCount("congress-bills") || ((feeds.federal && feeds.federal.items) || []).filter(function (i) {
      return i.kind === "bill";
    }).length;
    var fr = statusCount("federal-register") || ((feeds.federal && feeds.federal.items) || []).filter(function (i) {
      return i.kind === "federal_register";
    }).length;
    var votes =
      (statusCount("house-votes") || 0) + (statusCount("senate-votes") || 0) ||
      ((feeds.federal && feeds.federal.items) || []).filter(function (i) {
        return i.kind === "vote";
      }).length;
    var liveCount = 0;
    if (feeds.coverage && feeds.coverage.summary && feeds.coverage.summary.liveCount != null) {
      liveCount = feeds.coverage.summary.liveCount;
    }
    text($("#trust-counties"), String(liveCount || 0));
    text($("#kpi-bills"), fmt(bills));
    text($("#kpi-fr"), fmt(fr));
    text($("#kpi-votes"), fmt(votes));
    text($("#kpi-geo"), String(liveCount || 0));
    var dates = daysAgo(12);
    var federalItems = (feeds.federal && feeds.federal.items) || [];
    spark($("#spark-bills"), countByDate(federalItems, dates, function (i) { return i.kind === "bill"; }), cssVar("--cobalt"));
    spark($("#spark-fr"), countByDate(federalItems, dates, function (i) { return i.kind === "federal_register"; }), cssVar("--amber"));
    spark($("#spark-votes"), countByDate(federalItems, dates, function (i) { return i.kind === "vote"; }), cssVar("--emerald"));
    spark(
      $("#spark-geo"),
      countByDate((feeds.counties && feeds.counties.items) || [], dates),
      cssVar("--cobalt")
    );
  }

  function latest(items, n) {
    var rows = window.CivicDedupe ? CivicDedupe.unique(items || []) : items || [];
    return rows
      .slice()
      .sort(function (a, b) {
        return String(b.date || "").localeCompare(String(a.date || ""));
      })
      .slice(0, n);
  }

  function fillAlerts() {
    var host = $("#alert-list");
    if (!host) {
      return;
    }
    var rows = latest((feeds.federal && feeds.federal.items) || [], 3);
    host.replaceChildren();
    rows.forEach(function (item) {
      var row = document.createElement("a");
      row.className = "alert-row";
      row.href = recordHref(item);
      row.innerHTML =
        '<span class="src ' +
        sourceClass(item) +
        '">' +
        (item.source || "Record") +
        '</span><div><div class="t"></div><div class="m"></div></div><div class="amt"></div>';
      row.querySelector(".t").textContent = item.title || "Record";
      row.querySelector(".m").textContent = (item.date || "") + " · " + (item.documentType || item.kind || "");
      row.querySelector(".amt").textContent = item.identifier || "Open";
      host.appendChild(row);
    });
  }

  function fillDesk(filter) {
    var host = $("#priority-list");
    if (!host) {
      return;
    }
    var pool = latest((feeds.federal && feeds.federal.items) || [], 40);
    var flBills = ((feeds.bills && feeds.bills.items) || []).map(function (item) {
      return {
        kind: "bill",
        id: item.id,
        title: item.title && item.title.text ? item.title.text : item.citation,
        date: (item.status_timeline && item.status_timeline[0] && item.status_timeline[0].date) || "",
        source: item.jurisdiction === "fl" ? "Florida Legislature" : "Congress.gov",
        summary: item.plain_summary && item.plain_summary.text,
        identifier: item.citation,
        jurisdiction: item.jurisdiction,
        href: "bills/bill.html?id=" + encodeURIComponent(item.id),
      };
    });
    pool = window.CivicDedupe ? CivicDedupe.unique(flBills.concat(pool)) : flBills.concat(pool);
    host.replaceChildren();
    pool
      .filter(function (item) {
        return !filter || filter === "all" || kindFilter(item) === filter;
      })
      .slice(0, 6)
      .forEach(function (item) {
        var article = document.createElement("article");
        article.className = "pcard";
        article.setAttribute("data-f", kindFilter(item));
        var href = item.href || recordHref(item);
        article.innerHTML =
          '<div><div class="eye"><span class="cat"></span><span class="src"></span></div><h4><a></a></h4><p></p><div class="meta"></div></div><div class="side"><div class="val"></div><a class="pill solid">Open record</a></div>';
        article.querySelector(".cat").textContent = item.documentType || item.kind || "Record";
        article.querySelector(".src").textContent = item.source || "";
        article.querySelector(".src").className = "src " + sourceClass(item);
        var link = article.querySelector("h4 a");
        link.href = href;
        link.setAttribute("data-official", "1");
        link.textContent = item.title || "Record";
        article.querySelector("p").textContent = (item.summary || "Official record. Verify at the source.").slice(0, 220);
        article.querySelector(".meta").textContent = [item.source, item.date, item.identifier, item.asOf ? "as of " + item.asOf : ""]
          .filter(Boolean)
          .join(" · ");
        article.querySelector(".val").textContent = item.identifier || item.date || "";
        article.querySelector(".pill").href = href;
        host.appendChild(article);
      });
    if (!host.children.length) {
      var empty = document.createElement("p");
      empty.className = "fallback-note";
      empty.textContent = "No records in this feed.";
      host.appendChild(empty);
    }
  }

  function fillCounties() {
    var coverage = feeds.coverage;
    var counties = [];
    if (coverage && coverage.states) {
      coverage.states.forEach(function (state) {
        (state.counties || []).forEach(function (county) {
          counties.push(county);
        });
      });
    }
    var byName = {};
    counties.forEach(function (county) {
      byName[county.name] = county;
    });
    $all(".flmap path").forEach(function (path) {
      var name = path.getAttribute("data-c");
      var county = byName[name];
      var level = 1;
      if (county && county.status === "live") {
        level = 5;
        path.classList.add("hot");
      } else if (county && county.pack && county.pack.length > 6) {
        level = 3;
      } else if (county) {
        level = 2;
      }
      path.setAttribute("data-l", String(level));
    });
    var ranks = $("#county-ranks");
    if (ranks) {
      ranks.replaceChildren();
      counties
        .slice()
        .sort(function (a, b) {
          var as = a.status === "live" ? 2 : 1;
          var bs = b.status === "live" ? 2 : 1;
          return bs - as || String(a.name).localeCompare(String(b.name));
        })
        .slice(0, 9)
        .forEach(function (county, index) {
          var row = document.createElement("div");
          row.className = "rank";
          row.innerHTML = '<div class="n"><i></i><span></span></div><div class="bar"><b></b></div><div class="c"></div>';
          row.querySelector("i").textContent = String(index + 1);
          var countyLink = document.createElement("a");
          countyLink.href = "place/" + String(county.name || "").toLowerCase().replace(/\./g, "").replace(/\s+/g, "-") + ".html";
          countyLink.textContent = county.name;
          row.querySelector("span").replaceChildren(countyLink);
          row.querySelector("b").className = county.status === "live" ? "live" : "listed";
          row.querySelector(".c").textContent = county.status === "live" ? "Live" : "Listed";
          ranks.appendChild(row);
        });
    }
    var meetings = ((feeds.counties && feeds.counties.items) || []).length;
    var note = $("#county-fallback");
    if (note) {
      var live = counties.filter(function (c) { return c.status === "live"; }).length;
      note.textContent = meetings
        ? meetings + " county meeting records from " + live + " live county feeds. The other " + (67 - live) + " Florida counties are listed with statewide and federal coverage."
        : "No county meeting records are in the public feed yet. The map lists all 67 Florida counties.";
    }
    text($("#cov-counties"), "67");
    text($("#cov-packs"), String(counties.filter(function (c) { return c.status === "live"; }).length));
    text($("#cov-federal"), "1");
  }

  function fillDeadlines() {
    var host = $("#deadline-list");
    if (!host) {
      return;
    }
    var today = new Date().toISOString().slice(0, 10);
    var items = latest(
      ((feeds.deadlines && feeds.deadlines.items) || []).filter(function (item) {
        return String(item.date || "") >= today;
      }),
      40
    )
      .sort(function (a, b) {
        return String(a.date || "").localeCompare(String(b.date || ""));
      })
      .slice(0, 4);
    host.replaceChildren();
    items.forEach(function (item) {
      var row = document.createElement("a");
      row.className = "dl";
      row.href = item.recordId ? "r/federal_register/" + item.recordId + ".html" : "widgets/deadlines.html";
      var parts = String(item.date || "").split("-");
      row.innerHTML = '<div class="dd"><span></span><b></b></div><div><div class="t"></div><div class="m"></div></div>';
      row.querySelector(".dd span").textContent = parts[1] ? new Date(item.date + "T00:00:00").toLocaleString("en-US", { month: "short" }) : "";
      row.querySelector(".dd b").textContent = parts[2] || "";
      row.querySelector(".t").textContent = item.title || "Deadline";
      row.querySelector(".m").textContent = (item.kind || "") + " · " + (item.source || "");
      host.appendChild(row);
    });
    if (!items.length) {
      var empty = document.createElement("p");
      empty.className = "fallback-note";
      empty.textContent = "No upcoming deadlines in this feed.";
      host.appendChild(empty);
    }
  }

  function money(amount) {
    var n = Number(amount);
    if (!Number.isFinite(n)) {
      return "Amount not published";
    }
    if (n >= 1e9) {
      return (n / 1e9).toFixed(1) + " billion USD";
    }
    if (n >= 1e6) {
      return (n / 1e6).toFixed(1) + " million USD";
    }
    return n.toLocaleString("en-US") + " USD";
  }

  var tableSort = { key: "date", dir: -1 };

  function tableRows() {
    var awards = latest(
      ((feeds.awards && feeds.awards.items) || []).filter(function (item) {
        return item.kind === "award" || item.kind === "grant" || item.kind === "agency";
      }),
      12
    );
    var notices = latest(
      ((feeds.federal && feeds.federal.items) || []).filter(function (item) {
        return item.kind === "federal_register";
      }),
      6
    );
    return window.CivicDedupe ? CivicDedupe.unique(awards.concat(notices)) : awards.concat(notices);
  }

  function fillTable() {
    var body = $("#awards-body");
    if (!body) {
      return;
    }
    var query = (($("#award-q") && $("#award-q").value) || "").trim().toLowerCase();
    var place = ($("#award-place") && $("#award-place").value) || "";
    var rows = tableRows().filter(function (item) {
      var hay = [item.title, item.agency, item.place, item.source, item.identifier].join(" ").toLowerCase();
      if (query && hay.indexOf(query) === -1) {
        return false;
      }
      if (place === "FL") {
        return String(item.place || "").toUpperCase().indexOf("FL") !== -1;
      }
      if (place === "US") {
        return String(item.place || "United States").toUpperCase().indexOf("FL") === -1;
      }
      return true;
    });
    rows.sort(function (a, b) {
      var key = tableSort.key;
      var av = key === "amount" ? Number(a.amount || 0) : String(a[key] || a.title || "");
      var bv = key === "amount" ? Number(b.amount || 0) : String(b[key] || b.title || "");
      if (av < bv) {
        return -1 * tableSort.dir;
      }
      if (av > bv) {
        return 1 * tableSort.dir;
      }
      return 0;
    });
    body.replaceChildren();
    rows.slice(0, 8).forEach(function (item) {
      var tr = document.createElement("tr");
      var href = item.url || (item.kind === "federal_register" ? recordHref(item) : "money/awards.html");
      tr.innerHTML =
        '<td><div class="tt"><a></a></div><div class="id"></div></td><td><span class="src"></span></td><td></td><td></td><td class="r val"></td><td><span class="badge awarded"></span></td><td class="r"><a class="pill">Open</a></td>';
      tr.querySelector(".tt a").href = href;
      tr.querySelector(".tt a").setAttribute("data-official", "1");
      tr.querySelector(".tt a").textContent = item.title || "Record";
      tr.querySelector(".id").textContent = (item.date || "") + (item.asOf ? " · as of " + item.asOf : "");
      tr.querySelector(".src").textContent = item.source || "";
      tr.querySelector(".src").className = "src " + sourceClass(item);
      tr.children[2].textContent = item.agency || (item.agencies && item.agencies[0]) || "Agency listed on the official record";
      tr.children[3].textContent = item.place || "United States";
      tr.querySelector(".val").textContent = item.amount ? money(item.amount) : item.commentsCloseOn || item.documentType || "Notice";
      tr.querySelector(".badge").textContent = item.kind === "federal_register" ? "Published" : "Awarded";
      tr.querySelector(".pill").href = href;
      body.appendChild(tr);
    });
    if (!body.children.length) {
      var empty = document.createElement("tr");
      empty.innerHTML = '<td colspan="7"><div class="empty-reset"><p>No records match these filters.</p><button type="button" class="btn btn-ghost" id="award-reset">Reset filters</button></div></td>';
      body.appendChild(empty);
      var reset = document.getElementById("award-reset");
      if (reset) {
        reset.addEventListener("click", function () {
          if ($("#award-q")) {
            $("#award-q").value = "";
          }
          if ($("#award-place")) {
            $("#award-place").value = "";
          }
          fillTable();
        });
      }
    }
  }

  function bindUi() {
    var form = $("#home-search");
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var q = ($("#home-q") && $("#home-q").value.trim()) || "";
        var source = ($("#home-source") && $("#home-source").value) || "";
        var url = "search/index.html";
        var params = [];
        if (q) {
          params.push("q=" + encodeURIComponent(q));
        }
        if (source) {
          params.push("source=" + encodeURIComponent(source));
        }
        location.href = url + (params.length ? "?" + params.join("&") : "");
      });
    }
    $all(".chips .chip").forEach(function (chip) {
      chip.addEventListener("click", function () {
        $all(".chips .chip").forEach(function (other) {
          other.classList.remove("on");
        });
        chip.classList.add("on");
        var source = chip.getAttribute("data-source") || "";
        if ($("#home-source")) {
          $("#home-source").value = source;
        }
      });
    });
    $all("#tf button").forEach(function (button) {
      button.addEventListener("click", function () {
        $all("#tf button").forEach(function (other) {
          other.classList.remove("on");
        });
        button.classList.add("on");
        range = Number(button.getAttribute("data-tf") || 30);
        drawChart();
      });
    });
    if ($("#award-q")) {
      $("#award-q").addEventListener("input", fillTable);
    }
    if ($("#award-place")) {
      $("#award-place").addEventListener("change", fillTable);
    }
    $all("#awards-table .sort").forEach(function (button) {
      button.addEventListener("click", function () {
        var key = button.getAttribute("data-sort") || "title";
        if (tableSort.key === key) {
          tableSort.dir = tableSort.dir * -1;
        } else {
          tableSort.key = key;
          tableSort.dir = 1;
        }
        fillTable();
      });
    });
    $all("#feedTabs button").forEach(function (button) {
      button.addEventListener("click", function () {
        $all("#feedTabs button").forEach(function (other) {
          other.classList.remove("on");
        });
        button.classList.add("on");
        fillDesk(button.getAttribute("data-f") || "all");
      });
    });
    document.addEventListener("gw:jurisdiction", function () {
      fillDesk(($all("#feedTabs button.on")[0] && $all("#feedTabs button.on")[0].getAttribute("data-f")) || "all");
    });
  }

  bindUi();
  function applyBootstrap(boot) {
    if (!boot) {
      return;
    }
    feeds.status = boot.status || feeds.status;
    feeds.federal = { items: boot.federalItems || [] };
    feeds.awards = { items: boot.awards || [], updated: boot.updated };
    feeds.deadlines = { items: boot.deadlines || [] };
    feeds.counties = { items: boot.meetings || [] };
    feeds.bills = { items: boot.bills || [] };
    feeds.coverage = boot.coverage || feeds.coverage;
    feeds.activity = boot.activity || feeds.activity;
    fillCounts();
    drawChart();
    fillAlerts();
    fillDesk("all");
    fillCounties();
    fillDeadlines();
    fillTable();
  }

  load("data/home-bootstrap.json").then(function (boot) {
    applyBootstrap(boot);
    return Promise.all([
      load("data/status.json"),
      load("data/federal-recent.json"),
      load("data/awards.json"),
      load("data/deadlines-recent.json"),
      load("data/counties.json"),
      load("bills/bills.json"),
      load("data/county-coverage.json"),
      load("data/activity-velocity.json"),
    ]);
  }).then(function (rows) {
    if (!rows) {
      return;
    }
    feeds.status = rows[0] || feeds.status;
    feeds.federal = rows[1] || feeds.federal || { items: [] };
    feeds.awards = rows[2] || feeds.awards || { items: [] };
    feeds.deadlines = rows[3] || feeds.deadlines || { items: [] };
    feeds.counties = rows[4] || feeds.counties || { items: [] };
    feeds.bills = rows[5] || feeds.bills || { items: [] };
    feeds.coverage = rows[6] || feeds.coverage;
    feeds.activity = rows[7] || feeds.activity;
    fillCounts();
    drawChart();
    fillAlerts();
    fillDesk("all");
    fillCounties();
    fillDeadlines();
    fillTable();
  });
})();
