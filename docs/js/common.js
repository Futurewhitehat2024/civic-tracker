(function () {
  var config = window.CIVIC || {};
  var name = config.name || "Site";

  function setMeta(attr, key, value) {
    var selector = "meta[" + attr + '="' + key + '"]';
    var meta = document.querySelector(selector);
    if (!meta) {
      meta = document.createElement("meta");
      meta.setAttribute(attr, key);
      document.head.appendChild(meta);
    }
    meta.setAttribute("content", value);
  }

  function applyBrand() {
    var nodes = document.querySelectorAll("[data-site-name]");
    for (var i = 0; i < nodes.length; i++) {
      var node = nodes[i];
      if (node.tagName === "META") {
        node.setAttribute("content", name);
      } else {
        node.textContent = name;
      }
    }
    setMeta("name", "application-name", name);
    setMeta("property", "og:site_name", name);
    var page = document.body && document.body.getAttribute("data-page-title");
    if (document.title && document.title.indexOf(name) !== -1) {
      return;
    }
    if (page && page.indexOf(name) !== -1) {
      document.title = page;
      return;
    }
    document.title = page ? page + " | " + name : name;
  }

  var statusCache = null;

  function assetUrl(path) {
    var script = document.querySelector('script[src*="js/common.js"]');
    var root = script ? new URL("../", script.src) : new URL("./", location.href);
    return new URL(path, root).href;
  }

  function loadStatus() {
    if (statusCache) {
      return Promise.resolve(statusCache);
    }
    return loadFeed(assetUrl("data/status.json")).then(function (feed) {
      statusCache = feed;
      return feed;
    });
  }

  function collectorStamp(status) {
    var stamp = status && status.updated ? formatWhen(status.updated) : "";
    return stamp ? "Collector run " + stamp : "Collector run from the latest completed pass";
  }

  function showMessage(container, text, reset) {
    container.replaceChildren();
    var wrap = document.createElement("div");
    wrap.className = "empty empty-reset";
    wrap.setAttribute("role", "status");
    var p = document.createElement("p");
    p.textContent = text;
    wrap.appendChild(p);
    if (typeof reset === "function") {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-ghost";
      button.textContent = "Reset filters";
      button.addEventListener("click", reset);
      wrap.appendChild(button);
    }
    container.appendChild(wrap);
  }

  function loadFeed(url) {
    return fetch(url, { cache: "no-cache" }).then(function (res) {
      if (!res.ok) {
        throw new Error("HTTP " + res.status);
      }
      return res.json();
    });
  }

  function formatWhen(value) {
    if (!value) {
      return "—";
    }
    var date = new Date(value);
    if (Number.isNaN(date.getTime())) {
      return String(value);
    }
    return (
      date.toLocaleString("en-US", {
        timeZone: "America/New_York",
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
      }) + " ET"
    );
  }

  function safeUrl(url) {
    if (!url) {
      return null;
    }
    try {
      var parsed = new URL(url);
      if (parsed.protocol === "http:" || parsed.protocol === "https:") {
        return parsed.href;
      }
    } catch (err) {
      return null;
    }
    return null;
  }

  window.Civic = {
    name: name,
    EMPTY: "No records in this feed.",
    flagOn: function (flagName) {
      var flags = config.flags || {};
      return flags[flagName] === true;
    },
    applyBrand: applyBrand,
    showMessage: showMessage,
    loadFeed: loadFeed,
    formatWhen: formatWhen,
    safeUrl: safeUrl,
    loadStatus: loadStatus,
    collectorStamp: collectorStamp,
    stampFreshness: stampFreshness,
  };

  function stampFreshness() {
    var nodes = document.querySelectorAll("[data-freshness]");
    if (!nodes.length) {
      return;
    }
    loadStatus()
      .then(function (status) {
        var text = collectorStamp(status);
        for (var i = 0; i < nodes.length; i++) {
          nodes[i].textContent = text;
        }
      })
      .catch(function () {
        /* Keep the published fallback copy. */
      });
  }

  function contactHref(base, current) {
    var queryAt = String(current || "").indexOf("?");
    var query = queryAt === -1 ? "" : String(current).slice(queryAt);
    return String(base || "").split("?")[0] + query;
  }

  var contactUrl = config.contactUrl || "";
  var contactNodes = document.querySelectorAll("[data-contact-url]");
  for (var c = 0; c < contactNodes.length; c++) {
    if (contactUrl) {
      contactNodes[c].setAttribute(
        "href",
        contactHref(contactUrl, contactNodes[c].getAttribute("href"))
      );
    }
  }

  function formatStamp(value) {
    if (!value || String(value).indexOf("T") === -1) {
      return null;
    }
    var date = new Date(value);
    if (Number.isNaN(date.getTime())) {
      return null;
    }
    return (
      date.toLocaleString("en-US", {
        timeZone: "America/New_York",
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
      }) + " ET"
    );
  }

  function formatTimes() {
    var nodes = document.querySelectorAll("time[datetime]");
    for (var i = 0; i < nodes.length; i++) {
      var node = nodes[i];
      var raw = node.getAttribute("datetime");
      var formatted = formatStamp(raw);
      if (!formatted) {
        continue;
      }
      if (!node.getAttribute("title")) {
        node.setAttribute("title", raw);
      }
      node.textContent = formatted;
    }
    formatVisibleIso();
  }

  function formatVisibleIso() {
    var iso = /\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})/g;
    var root = document.querySelector("main") || document.body;
    if (!root) {
      return;
    }
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    var node = walker.nextNode();
    while (node) {
      var value = node.nodeValue || "";
      if (iso.test(value)) {
        node.nodeValue = value.replace(iso, function (stamp) {
          return formatStamp(stamp) || stamp;
        });
      }
      iso.lastIndex = 0;
      node = walker.nextNode();
    }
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
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 100 8");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", label);
    var parts = totals.senate
      ? [[totals.yea, "#1c1b19"], [totals.nay, "#5e5a54"]]
      : [[totals.yea, "#1c1b19"], [totals.nay, "#5e5a54"], [totals.present, "#1d4a3c"], [totals.notVoting, "#6f6a62"]];
    var sum = parts.reduce(function (acc, part) {
      return acc + part[0];
    }, 0) || 1;
    var x = 0;
    parts.forEach(function (part) {
      if (!part[0]) {
        return;
      }
      var width = (part[0] / sum) * 100;
      var rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
      rect.setAttribute("x", String(x));
      rect.setAttribute("y", "0");
      rect.setAttribute("width", String(Math.max(width - 0.6, 0.4)));
      rect.setAttribute("height", "8");
      rect.setAttribute("fill", part[1]);
      svg.appendChild(rect);
      x += width;
    });
    var caption = document.createElement("figcaption");
    caption.textContent = label;
    figure.appendChild(svg);
    figure.appendChild(caption);
    return figure;
  }

  function polishRecord() {
    var meta = document.querySelector("main > p.meta");
    var isVote = Boolean(meta && meta.textContent.indexOf("Vote") === 0);
    if (meta && !meta.querySelector(".meta-pill")) {
      var bits = meta.textContent.split(" · ").filter(Boolean);
      if (bits.length > 1) {
        meta.classList.add("meta-pills");
        meta.replaceChildren();
        bits.forEach(function (bit) {
          var pill = document.createElement("span");
          pill.className = "meta-pill";
          pill.textContent = bit;
          meta.appendChild(pill);
        });
      }
    }
    if (!isVote || document.querySelector(".vote-split")) {
      return;
    }
    var summaryHeading = null;
    var headings = document.querySelectorAll("main h2");
    for (var h = 0; h < headings.length; h++) {
      if (headings[h].textContent === "Summary from the source") {
        summaryHeading = headings[h];
      }
    }
    var summaryNode = summaryHeading && summaryHeading.nextElementSibling;
    var totals = parseVote(summaryNode ? summaryNode.textContent : "");
    var section = summaryHeading && summaryHeading.parentNode;
    if (totals && section && section.parentNode) {
      section.parentNode.insertBefore(voteFigure(totals), section.nextSibling);
    }
  }

  applyBrand();
  formatTimes();
  polishRecord();
  stampFreshness();
})();
