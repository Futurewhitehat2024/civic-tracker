(function () {
  var input = document.getElementById("county-q");
  var lookup = { cities: {}, zips: {} };

  function slug(name) {
    return String(name || "")
      .toLowerCase()
      .replace(/\./g, "")
      .replace(/'/g, "")
      .replace(/\s+/g, "-");
  }

  function apply() {
    if (!input) {
      return;
    }
    var query = input.value.trim().toLowerCase();
    var mapped = "";
    if (query) {
      if (lookup.cities[query]) {
        mapped = lookup.cities[query].toLowerCase();
      } else if (/^\d{5}$/.test(query) && lookup.zips[query.slice(0, 3)]) {
        mapped = lookup.zips[query.slice(0, 3)].toLowerCase();
      } else if (/^\d{3}$/.test(query) && lookup.zips[query]) {
        mapped = lookup.zips[query].toLowerCase();
      }
    }
    document.querySelectorAll("#live-counties .county-card, #listed-counties .county-card, #listed-counties li").forEach(function (node) {
      var text = (node.textContent || "").toLowerCase();
      var hit = !query || text.indexOf(query) !== -1 || (mapped && text.indexOf(mapped) !== -1);
      node.hidden = !hit;
    });
    if (mapped && query && document.getElementById("county-match")) {
      document.getElementById("county-match").textContent =
        "Matched " + (lookup.cities[query] || lookup.zips[query] || lookup.zips[query.slice(0, 3)]) + " County.";
    }
  }

  function go(name) {
    if (!name) {
      return;
    }
    var prefix = /\/place(\/|$)/.test(location.pathname) ? "" : "place/";
    location.href = prefix + slug(name) + ".html";
  }

  document.querySelectorAll(".flmap path[data-c]").forEach(function (path) {
    path.setAttribute("tabindex", "0");
    path.setAttribute("role", "link");
    path.addEventListener("click", function () {
      go(path.getAttribute("data-c"));
    });
    path.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        go(path.getAttribute("data-c"));
      }
    });
  });

  if (input) {
    input.addEventListener("input", apply);
    var form = document.getElementById("county-lookup");
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        apply();
        var query = input.value.trim().toLowerCase();
        var name = lookup.cities[query] || lookup.zips[query] || lookup.zips[query.slice(0, 3)];
        if (!name) {
          var cards = document.querySelectorAll("#live-counties .county-card:not([hidden]), #listed-counties .county-card:not([hidden])");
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
      apply();
    })
    .catch(function () {
      return null;
    });
})();
