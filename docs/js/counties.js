(function () {
  var input = document.getElementById("county-q");
  var lookup = { cities: {}, zips: {}, counties: [] };

  function slug(name) {
    return String(name || "")
      .toLowerCase()
      .replace(/\./g, "")
      .replace(/'/g, "")
      .replace(/\s+/g, "-");
  }

  function countyNames() {
    var names = [];
    document.querySelectorAll("#live-counties .county-card h2 a, #listed-counties .county-card h2 a").forEach(function (link) {
      names.push(link.textContent.replace(/ County$/i, ""));
    });
    return names;
  }

  function fillSuggest() {
    var list = document.getElementById("county-suggest");
    if (!list) {
      return;
    }
    list.replaceChildren();
    var seen = {};
    function add(value) {
      var key = String(value || "").trim();
      if (!key || seen[key.toLowerCase()]) {
        return;
      }
      seen[key.toLowerCase()] = true;
      var option = document.createElement("option");
      option.value = key;
      list.appendChild(option);
    }
    countyNames().forEach(add);
    Object.keys(lookup.cities || {}).forEach(function (city) {
      add(
        city.replace(/\b\w/g, function (ch) {
          return ch.toUpperCase();
        })
      );
    });
    ["34102", "34112", "34119", "33101", "33602", "32801", "32202", "32301"].forEach(add);
  }

  function resolve(query) {
    if (!query) {
      return "";
    }
    if (lookup.cities[query]) {
      return lookup.cities[query];
    }
    if (/^\d{5}$/.test(query) && lookup.zips[query.slice(0, 3)]) {
      return lookup.zips[query.slice(0, 3)];
    }
    if (/^\d{3}$/.test(query) && lookup.zips[query]) {
      return lookup.zips[query];
    }
    var names = countyNames();
    for (var i = 0; i < names.length; i++) {
      if (names[i].toLowerCase() === query || names[i].toLowerCase() === query.replace(/\s+county$/i, "")) {
        return names[i];
      }
    }
    return "";
  }

  function apply() {
    if (!input) {
      return;
    }
    var query = input.value.trim().toLowerCase();
    var mapped = resolve(query);
    var mappedText = mapped ? mapped.toLowerCase() : "";
    document.querySelectorAll("#live-counties .county-card, #listed-counties .county-card, #listed-counties li").forEach(function (node) {
      var text = (node.textContent || "").toLowerCase();
      var hit = !query || text.indexOf(query) !== -1 || (mappedText && text.indexOf(mappedText) !== -1);
      node.hidden = !hit;
    });
    var row = document.getElementById("county-suggest-row");
    if (row) {
      row.replaceChildren();
      if (query) {
        var hits = [];
        countyNames().forEach(function (name) {
          if (name.toLowerCase().indexOf(query) !== -1 || (mapped && name === mapped)) {
            hits.push(name);
          }
        });
        Object.keys(lookup.cities || {}).forEach(function (city) {
          if (city.indexOf(query) !== -1 && hits.indexOf(lookup.cities[city]) === -1) {
            hits.push(lookup.cities[city]);
          }
        });
        hits.slice(0, 8).forEach(function (name) {
          var button = document.createElement("button");
          button.type = "button";
          button.textContent = name + " County";
          button.addEventListener("click", function () {
            go(name);
          });
          row.appendChild(button);
        });
        row.hidden = hits.length === 0;
      } else {
        row.hidden = true;
      }
    }
    if (mapped && query && document.getElementById("county-match")) {
      document.getElementById("county-match").textContent = "Matched " + mapped + " County.";
    }
  }

  function go(name) {
    if (!name) {
      return;
    }
    var prefix = /\/place(\/|$)/.test(location.pathname) ? "" : "place/";
    location.href = prefix + slug(name) + ".html";
  }

  function countyMeetings(name) {
    var cards = document.querySelectorAll("#live-counties .county-card");
    for (var i = 0; i < cards.length; i++) {
      var heading = cards[i].querySelector("h2 a");
      var label = heading ? heading.textContent.replace(/ County$/i, "") : "";
      if (label === name) {
        var meta = cards[i].querySelector(".meta");
        var match = meta ? String(meta.textContent || "").match(/(\d+)/) : null;
        return match ? Number(match[1]) : 0;
      }
    }
    return 0;
  }

  function isLiveCounty(name) {
    var live = false;
    document.querySelectorAll("#live-counties .county-card h2 a").forEach(function (link) {
      if (link.textContent.replace(/ County$/i, "") === name) {
        live = true;
      }
    });
    return live;
  }

  function showCountySummary(name) {
    var panel = document.getElementById("county-summary");
    if (!panel || !name) {
      return;
    }
    var live = isLiveCounty(name);
    var meetings = countyMeetings(name);
    var title = document.getElementById("county-summary-name");
    var badge = document.getElementById("county-summary-badge");
    var meta = document.getElementById("county-summary-meetings");
    var open = document.getElementById("county-summary-open");
    if (title) {
      title.textContent = name + " County";
    }
    if (badge) {
      badge.className = live ? "badge-live" : "badge-listed";
      badge.textContent = live ? "LIVE MEETING FEED" : "STATEWIDE COVERAGE";
    }
    if (meta) {
      meta.textContent = live
        ? meetings + " published meeting records"
        : "Statewide Florida Legislature and federal coverage";
    }
    if (open) {
      open.hidden = false;
      open.href = slug(name) + ".html";
      open.textContent = "Open " + name + " briefing";
    }
    document.querySelectorAll(".place-map .flmap path[data-c]").forEach(function (path) {
      var match = path.getAttribute("data-c") === name;
      path.classList.toggle("is-selected", match);
      path.classList.toggle("is-hover", match);
    });
  }

  function bindMap(root) {
    (root || document).querySelectorAll(".flmap path[data-c]").forEach(function (path) {
      path.setAttribute("tabindex", "0");
      path.setAttribute("role", "button");
      path.addEventListener("mouseenter", function () {
        path.classList.add("is-hover");
        showCountySummary(path.getAttribute("data-c"));
      });
      path.addEventListener("mouseleave", function () {
        if (!path.classList.contains("is-selected")) {
          path.classList.remove("is-hover");
        }
      });
      path.addEventListener("focus", function () {
        path.classList.add("is-hover");
        showCountySummary(path.getAttribute("data-c"));
      });
      path.addEventListener("blur", function () {
        if (!path.classList.contains("is-selected")) {
          path.classList.remove("is-hover");
        }
      });
      path.addEventListener("click", function () {
        var name = path.getAttribute("data-c");
        if (document.getElementById("county-summary")) {
          showCountySummary(name);
          return;
        }
        go(name);
      });
      path.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          var name = path.getAttribute("data-c");
          if (document.getElementById("county-summary")) {
            showCountySummary(name);
            return;
          }
          go(name);
        }
      });
    });
  }

  function paintPlaceMap() {
    var live = {};
    document.querySelectorAll("#live-counties .county-card h2 a").forEach(function (link) {
      live[link.textContent.replace(/ County$/i, "")] = true;
    });
    document.querySelectorAll(".place-map .flmap path[data-c]").forEach(function (path) {
      path.classList.toggle("live", Boolean(live[path.getAttribute("data-c")]));
    });
  }

  bindMap(document);
  paintPlaceMap();

  if (input) {
    input.addEventListener("input", apply);
    var form = document.getElementById("county-lookup");
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        apply();
        var query = input.value.trim().toLowerCase();
        var name = resolve(query);
        if (!name) {
          var cards = document.querySelectorAll(
            "#live-counties .county-card:not([hidden]), #listed-counties .county-card:not([hidden])"
          );
          if (cards.length === 1) {
            var heading = cards[0].querySelector("h2 a");
            name = heading ? heading.textContent.replace(/ County$/i, "") : "";
          } else if (query) {
            name = query.replace(/\s+county$/i, "");
          }
        }
        if (name) {
          go(name);
        }
      });
    }
  }

  var lookupUrl = /\/place(\/|$)/.test(location.pathname)
    ? "../data/county-lookup.json"
    : "data/county-lookup.json";
  fetch(lookupUrl, { cache: "no-cache" })
    .then(function (res) {
      return res.ok ? res.json() : lookup;
    })
    .then(function (payload) {
      lookup = payload || lookup;
      fillSuggest();
      apply();
    })
    .catch(function () {
      fillSuggest();
      return null;
    });
})();
