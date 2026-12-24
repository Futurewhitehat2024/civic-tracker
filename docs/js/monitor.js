(function () {
  var ACCOUNT = "gw-account";
  var WATCH = "gw-watchlist";
  var ALERTS = "gw-alerts";

  function read(key, fallback) {
    try {
      var raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (err) {
      return fallback;
    }
  }

  function write(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (err) {
      /* Ignore blocked storage. */
    }
  }

  function account() {
    return read(ACCOUNT, null);
  }

  function saveAccount(profile) {
    write(ACCOUNT, profile);
  }

  function watchlist() {
    var rows = read(WATCH, []);
    return Array.isArray(rows) ? rows : [];
  }

  function saveWatchlist(rows) {
    write(WATCH, rows);
  }

  function alerts() {
    var prefs = read(ALERTS, null);
    if (!prefs || typeof prefs !== "object") {
      return { rules: true, bills: true, awards: true, counties: true };
    }
    return prefs;
  }

  function saveAlerts(prefs) {
    write(ALERTS, prefs);
  }

  window.CivicMonitor = {
    account: account,
    saveAccount: saveAccount,
    watchlist: watchlist,
    saveWatchlist: saveWatchlist,
    alerts: alerts,
    saveAlerts: saveAlerts,
  };

  var page = document.body && document.body.getAttribute("data-monitor");
  if (!page) {
    return;
  }

  function $(sel) {
    return document.querySelector(sel);
  }

  if (page === "account") {
    var form = $("#account-form");
    var status = $("#account-status");
    var current = account();
    if (current && $("#display-name")) {
      $("#display-name").value = current.name || "";
    }
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var name = ($("#display-name") && $("#display-name").value.trim()) || "Reader";
        saveAccount({ name: name, created: new Date().toISOString() });
        if (status) {
          status.textContent = "Saved on this device. Open the watchlist to follow sources.";
        }
      });
    }
    if (status && current) {
      status.textContent = "This device already has a free account named " + current.name + ".";
    }
  }

  if (page === "watch") {
    var list = $("#watch-list");
    var add = $("#watch-form");
    function renderWatch() {
      if (!list) {
        return;
      }
      list.replaceChildren();
      var rows = watchlist();
      if (!rows.length) {
        var empty = document.createElement("p");
        empty.className = "empty";
        empty.textContent = "No sources are on this watchlist yet. Add a jurisdiction or feed to start monitoring.";
        list.appendChild(empty);
        return;
      }
      rows.forEach(function (row, index) {
        var item = document.createElement("article");
        item.className = "card";
        var title = document.createElement("h2");
        title.textContent = row.label;
        item.appendChild(title);
        var meta = document.createElement("p");
        meta.className = "meta";
        meta.textContent = "Saved on this device · " + (row.added || "");
        item.appendChild(meta);
        var remove = document.createElement("button");
        remove.type = "button";
        remove.className = "btn btn-ghost";
        remove.textContent = "Remove";
        remove.addEventListener("click", function () {
          var next = watchlist().filter(function (_row, i) {
            return i !== index;
          });
          saveWatchlist(next);
          renderWatch();
        });
        item.appendChild(remove);
        list.appendChild(item);
      });
    }
    if (add) {
      add.addEventListener("submit", function (event) {
        event.preventDefault();
        var select = $("#watch-source");
        var label = select && select.options[select.selectedIndex] ? select.options[select.selectedIndex].text : "";
        var value = select ? select.value : "";
        if (!value) {
          return;
        }
        var rows = watchlist();
        if (!rows.some(function (row) { return row.id === value; })) {
          rows.push({ id: value, label: label, added: new Date().toISOString().slice(0, 10) });
          saveWatchlist(rows);
        }
        renderWatch();
      });
    }
    renderWatch();
  }

  if (page === "alerts") {
    var prefs = alerts();
    ["rules", "bills", "awards", "counties"].forEach(function (key) {
      var box = $("#alert-" + key);
      if (box) {
        box.checked = prefs[key] !== false;
      }
    });
    var alertForm = $("#alert-form");
    var alertStatus = $("#alert-status");
    if (alertForm) {
      alertForm.addEventListener("submit", function (event) {
        event.preventDefault();
        saveAlerts({
          rules: Boolean($("#alert-rules") && $("#alert-rules").checked),
          bills: Boolean($("#alert-bills") && $("#alert-bills").checked),
          awards: Boolean($("#alert-awards") && $("#alert-awards").checked),
          counties: Boolean($("#alert-counties") && $("#alert-counties").checked),
        });
        if (alertStatus) {
          alertStatus.textContent = "Alert preferences saved on this device.";
        }
      });
    }
    var feedHost = $("#alert-feed");
    if (feedHost && window.Civic) {
      Promise.all([
        Civic.loadFeed("data/federal-recent.json").catch(function () { return { items: [] }; }),
        Civic.loadFeed("data/awards.json").catch(function () { return { items: [] }; }),
        Civic.loadFeed("data/counties.json").catch(function () { return { items: [] }; }),
      ]).then(function (rows) {
        var prefsNow = alerts();
        var items = [];
        if (prefsNow.rules !== false || prefsNow.bills !== false) {
          items = items.concat((rows[0].items || []).filter(function (item) {
            if (item.kind === "federal_register") {
              return prefsNow.rules !== false;
            }
            if (item.kind === "bill" || item.kind === "vote") {
              return prefsNow.bills !== false;
            }
            return true;
          }));
        }
        if (prefsNow.awards !== false) {
          items = items.concat((rows[1].items || []).filter(function (item) {
            return item.kind === "award" || item.kind === "grant";
          }));
        }
        if (prefsNow.counties !== false) {
          items = items.concat(rows[2].items || []);
        }
        items = (window.CivicDedupe ? CivicDedupe.unique(items) : items).slice(0, 12);
        feedHost.replaceChildren();
        if (!items.length) {
          Civic.showMessage(feedHost, "No matching records for the selected alert types.");
          return;
        }
        items.forEach(function (item) {
          var article = document.createElement("article");
          article.className = "card";
          var heading = document.createElement("h2");
          var link = document.createElement("a");
          link.href = item.url || (item.kind && item.id ? "r/" + item.kind + "/" + item.id + ".html" : "index.html");
          link.textContent = item.title || "Record";
          heading.appendChild(link);
          article.appendChild(heading);
          var meta = document.createElement("p");
          meta.className = "meta";
          meta.textContent = [item.source, item.date, item.identifier].filter(Boolean).join(" · ");
          article.appendChild(meta);
          feedHost.appendChild(article);
        });
      });
    }
  }
})();
