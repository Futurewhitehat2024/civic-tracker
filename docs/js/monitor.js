(function () {
  var session = window.CivicSession;
  if (!session) {
    return;
  }

  window.CivicMonitor = {
    account: session.localAccount,
    saveAccount: session.saveLocalAccount,
    watchlist: session.watchlist,
    saveWatchlist: session.saveWatchlist,
    alerts: session.alerts,
    saveAlerts: session.saveAlerts,
  };

  var page = document.body && document.body.getAttribute("data-monitor");
  if (!page) {
    return;
  }

  function $(sel) {
    return document.querySelector(sel);
  }

  function planId() {
    return session.currentPlan();
  }

  function setStatus(node, text) {
    if (node) {
      node.textContent = text;
    }
  }

  if (page === "account") {
    var form = $("#account-form");
    var hostedForm = $("#hosted-form");
    var status = $("#account-status");
    var current = session.localAccount();
    if (current && $("#display-name")) {
      $("#display-name").value = current.name || current.display_name || "";
    }
    session.hosted().then(function (live) {
      var hostedBox = $("#hosted-account");
      var localBox = $("#local-account");
      if (hostedBox) {
        hostedBox.hidden = !live;
      }
      if (localBox) {
        localBox.hidden = live;
      }
      var mode = $("#account-mode");
      if (mode) {
        mode.textContent = live ? "Hosted account" : "Local preview on this device";
      }
      if (status) {
        status.textContent = live
          ? "Hosted accounts sync watchlists and alert preferences when the plan includes them."
          : "Your free account works immediately in this browser. Watchlists and alert preferences stay with you while you explore.";
      }
    });
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        var age = $("#age-confirm");
        if (age && !age.checked) {
          setStatus(status, "Confirm that you are 18 or older to create a free account.");
          return;
        }
        var name = ($("#display-name") && $("#display-name").value.trim()) || "Reader";
        session.saveLocalAccount({
          name: name,
          display_name: name,
          plan: "free",
          created: new Date().toISOString(),
        });
        setStatus(status, "Saved on this device. Open the watchlist to follow sources.");
      });
    }
    if (hostedForm) {
      hostedForm.addEventListener("submit", function (event) {
        event.preventDefault();
        var mode = hostedForm.getAttribute("data-mode") || "signup";
        var age = $("#hosted-age");
        if (mode === "signup" && age && !age.checked) {
          setStatus(status, "Confirm that you are 18 or older to create a free account.");
          return;
        }
        session.api("/api/auth", {
          method: "POST",
          body: {
            action: mode,
            email: ($("#hosted-email") && $("#hosted-email").value.trim()) || "",
            password: ($("#hosted-password") && $("#hosted-password").value) || "",
            display_name: ($("#hosted-name") && $("#hosted-name").value.trim()) || "Reader",
            age_18_confirmed: true,
          },
        }).then(function (result) {
          if (!result.ok || !result.body.access_token) {
            setStatus(status, (result.body && result.body.error) || "The hosted account request failed.");
            return;
          }
          session.setToken(result.body.access_token);
          return session.api("/api/accounts", {
            method: "POST",
            body: {
              age_18_confirmed: true,
              display_name: ($("#hosted-name") && $("#hosted-name").value.trim()) || "Reader",
            },
          }).then(function () {
            session.saveLocalAccount({
              name: ($("#hosted-name") && $("#hosted-name").value.trim()) || "Reader",
              email: result.body.user && result.body.user.email,
              plan: "free",
              hosted: true,
            });
            setStatus(status, "Account saved. Open the watchlist to follow sources.");
          });
        });
      });
    }
    var signinToggle = $("#use-signin");
    if (signinToggle && hostedForm) {
      signinToggle.addEventListener("click", function () {
        var next = hostedForm.getAttribute("data-mode") === "signin" ? "signup" : "signin";
        hostedForm.setAttribute("data-mode", next);
        signinToggle.textContent = next === "signin" ? "Need a free account?" : "Have an account? Sign in";
        var submit = hostedForm.querySelector("button[type=submit]");
        if (submit) {
          submit.textContent = next === "signin" ? "Sign in" : "Create free account";
        }
      });
    }
    if (status && current && current.name) {
      status.textContent = "This device already has a free account named " + current.name + ".";
    }
  }

  if (page === "watch") {
    var list = $("#watch-list");
    var add = $("#watch-form");
    function renderWatch(rows) {
      if (!list) {
        return;
      }
      list.replaceChildren();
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
        meta.textContent = (row.synced ? "Synced to the account" : "Saved on this device") + " · " + (row.added || "");
        item.appendChild(meta);
        var remove = document.createElement("button");
        remove.type = "button";
        remove.className = "btn btn-ghost";
        remove.textContent = "Remove";
        remove.addEventListener("click", function () {
          var next = session.watchlist().filter(function (_row, i) {
            return i !== index;
          });
          session.saveWatchlist(next);
          if (row.remote_id && session.token()) {
            session.api("/api/watchlists?id=" + encodeURIComponent(row.remote_id), { method: "DELETE" });
          }
          renderWatch(session.watchlist());
        });
        item.appendChild(remove);
        list.appendChild(item);
      });
    }
    function loadWatch() {
      var local = session.watchlist();
      if (!session.token() || !window.CivicTiers || !CivicTiers.allows(planId(), "watchlist_sync")) {
        renderWatch(local);
        return;
      }
      session.api("/api/watchlists").then(function (result) {
        if (result.ok && result.body.sync && Array.isArray(result.body.items)) {
          var mapped = result.body.items.map(function (row) {
            return {
              id: row.target_id,
              label: row.label,
              added: String(row.created_at || "").slice(0, 10),
              synced: true,
              remote_id: row.id,
            };
          });
          session.saveWatchlist(mapped);
          renderWatch(mapped);
          return;
        }
        renderWatch(local);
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
        var rows = session.watchlist();
        if (!rows.some(function (row) { return row.id === value; })) {
          rows.push({ id: value, label: label, added: new Date().toISOString().slice(0, 10) });
          session.saveWatchlist(rows);
        }
        if (session.token() && window.CivicTiers && CivicTiers.allows(planId(), "watchlist_sync")) {
          session.api("/api/watchlists", {
            method: "POST",
            body: { kind: "feed", target_id: value, label: label, jurisdiction: value },
          }).then(loadWatch);
          return;
        }
        renderWatch(session.watchlist());
      });
    }
    loadWatch();
  }

  if (page === "alerts") {
    var prefs = session.alerts();
    ["rules", "bills", "awards", "counties", "deadlines"].forEach(function (key) {
      var box = $("#alert-" + key);
      if (box) {
        box.checked = prefs[key] !== false;
      }
    });
    if ($("#alert-email")) {
      $("#alert-email").checked = prefs.email_enabled === true;
    }
    if ($("#alert-sms")) {
      $("#alert-sms").checked = prefs.sms_enabled === true;
    }
    if ($("#alert-phone") && prefs.sms_phone) {
      $("#alert-phone").value = prefs.sms_phone;
    }
    var alertForm = $("#alert-form");
    var alertStatus = $("#alert-status");
    if (alertForm) {
      alertForm.addEventListener("submit", function (event) {
        event.preventDefault();
        var next = {
          rules: Boolean($("#alert-rules") && $("#alert-rules").checked),
          bills: Boolean($("#alert-bills") && $("#alert-bills").checked),
          awards: Boolean($("#alert-awards") && $("#alert-awards").checked),
          counties: Boolean($("#alert-counties") && $("#alert-counties").checked),
          deadlines: Boolean($("#alert-deadlines") && $("#alert-deadlines").checked),
          email_enabled: Boolean($("#alert-email") && $("#alert-email").checked),
          sms_enabled: Boolean($("#alert-sms") && $("#alert-sms").checked),
          sms_phone: ($("#alert-phone") && $("#alert-phone").value.trim()) || "",
          cadence: ($("#alert-cadence") && $("#alert-cadence").value) || "daily",
        };
        session.saveAlerts(next);
        if (session.token()) {
          session.api("/api/alerts", {
            method: "POST",
            body: {
              email_enabled: next.email_enabled,
              sms_enabled: next.sms_enabled,
              sms_phone: next.sms_phone,
              cadence: next.cadence,
              rulemaking: next.rules,
              awards: next.awards,
              bills: next.bills,
              deadlines: next.deadlines,
              counties: next.counties,
            },
          }).then(function (result) {
            setStatus(
              alertStatus,
              result.ok
                ? "Alert preferences saved. Email alerts use free-tier delivery. SMS alerts require an approved SMS provider."
                : ((result.body && result.body.error) || "Alert preferences saved on this device."),
            );
          });
          return;
        }
        setStatus(
          alertStatus,
          "Alert preferences saved on this device. Email alerts use free-tier delivery. SMS alerts require an approved SMS provider.",
        );
      });
    }
    var feedHost = $("#alert-feed");
    if (feedHost && window.Civic) {
      Promise.all([
        Civic.loadFeed("data/federal-recent.json").catch(function () { return { items: [] }; }),
        Civic.loadFeed("data/awards.json").catch(function () { return { items: [] }; }),
        Civic.loadFeed("data/counties.json").catch(function () { return { items: [] }; }),
        Civic.loadFeed("data/deadlines.json").catch(function () { return { items: [] }; }),
      ]).then(function (rows) {
        var prefsNow = session.alerts();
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
        if (prefsNow.deadlines !== false) {
          items = items.concat(rows[3].items || []);
        }
        if (window.CivicTiers) {
          items = items.filter(function (item) {
            return !item.date || CivicTiers.withinHistory(planId(), item.date);
          });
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

  if (page === "plans") {
    var host = $("#plan-grid");
    if (host && window.CivicTiers) {
      host.replaceChildren();
      ["free", "pro", "business"].forEach(function (id) {
        var plan = CivicTiers.plan(id);
        var card = document.createElement("article");
        card.className = "card plan-card";
        var title = document.createElement("h2");
        title.textContent = plan.label;
        card.appendChild(title);
        var list = document.createElement("ul");
        var lines = [];
        if (id === "free") {
          lines = [
            "Federal feeds plus one state or local feed",
            "30-day archive",
            "Watchlists stored in this browser",
            "Up to 3 saved searches",
          ];
        } else if (id === "pro") {
          lines = [
            "Multiple states and every live Florida county feed",
            "1-year history",
            "Watchlists synced to the account",
            "Email alerts with free-tier delivery",
          ];
        } else {
          lines = [
            "Full historical dataset",
            "Bulk CSV and JSON export",
            "Webhook alerts",
            "Multi-seat workspaces",
          ];
        }
        lines.forEach(function (line) {
          var item = document.createElement("li");
          item.textContent = line;
          list.appendChild(item);
        });
        card.appendChild(list);
        host.appendChild(card);
      });
    }
  }

  if (page === "search") {
    var saveBtn = $("#save-search");
    var savedHost = $("#saved-searches");
    function renderSearches() {
      if (!savedHost) {
        return;
      }
      savedHost.replaceChildren();
      var rows = session.searches();
      if (!rows.length) {
        var empty = document.createElement("p");
        empty.className = "note";
        empty.textContent = "No saved searches yet.";
        savedHost.appendChild(empty);
        return;
      }
      rows.forEach(function (row, index) {
        var item = document.createElement("p");
        var link = document.createElement("a");
        link.href = "search.html?q=" + encodeURIComponent(row.query);
        link.textContent = row.name || row.query;
        item.appendChild(link);
        var remove = document.createElement("button");
        remove.type = "button";
        remove.className = "btn btn-ghost";
        remove.textContent = "Remove";
        remove.addEventListener("click", function () {
          var next = session.searches().filter(function (_row, i) { return i !== index; });
          session.saveSearches(next);
          renderSearches();
        });
        item.appendChild(remove);
        savedHost.appendChild(item);
      });
    }
    if (saveBtn) {
      saveBtn.addEventListener("click", function () {
        var input = $("#q");
        var query = input ? input.value.trim() : "";
        if (query.length < 2) {
          return;
        }
        var limit = window.CivicTiers ? CivicTiers.plan(planId()).saved_searches : 3;
        var rows = session.searches();
        if (rows.length >= limit) {
          return;
        }
        rows.push({ name: query, query: query });
        session.saveSearches(rows);
        if (session.token()) {
          session.api("/api/searches", { method: "POST", body: { name: query, query: query } });
        }
        renderSearches();
      });
    }
    renderSearches();
  }
})();
