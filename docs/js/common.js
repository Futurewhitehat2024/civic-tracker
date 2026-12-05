(function () {
  var config = window.CIVIC || {};
  var name = config.name || "Site";

  function applyBrand() {
    var nodes = document.querySelectorAll("[data-site-name]");
    for (var i = 0; i < nodes.length; i++) {
      nodes[i].textContent = name;
    }
    var page = document.body && document.body.getAttribute("data-page-title");
    document.title = page ? page + " · " + name : name;
  }

  function fillLinks(selector, href) {
    if (!href) {
      return;
    }
    var nodes = document.querySelectorAll(selector);
    for (var i = 0; i < nodes.length; i++) {
      nodes[i].setAttribute("href", href);
    }
  }

  function contactHref(base, current) {
    var queryAt = String(current || "").indexOf("?");
    var query = queryAt === -1 ? "" : String(current).slice(queryAt);
    return String(base || "").split("?")[0] + query;
  }

  function applyConfigLinks() {
    var repository = config.repository || "";
    var contactUrl = config.contactUrl || "";
    var contactEmail = String(config.contactEmail || "").trim();
    fillLinks("[data-repository]", repository);
    var contactNodes = document.querySelectorAll("[data-contact-url]");
    for (var c = 0; c < contactNodes.length; c++) {
      var node = contactNodes[c];
      node.setAttribute("href", contactHref(contactUrl, node.getAttribute("href")));
    }
    var mailNodes = document.querySelectorAll("[data-contact-email]");
    for (var i = 0; i < mailNodes.length; i++) {
      var node = mailNodes[i];
      if (!contactEmail) {
        node.remove();
        continue;
      }
      node.setAttribute("href", "mailto:" + contactEmail);
      if (!node.textContent.trim()) {
        node.textContent = contactEmail;
      }
    }
    var footer = document.querySelector(".site-footer");
    var inLegal = /\/legal\//.test(window.location.pathname || "");
    function legalHref(file) {
      return (inLegal ? "" : "legal/") + file;
    }
    function rootHref(file) {
      return (inLegal ? "../" : "") + file;
    }
    if (footer && !footer.querySelector("[data-legal-nav]")) {
      var nav = document.createElement("nav");
      nav.setAttribute("aria-label", "Legal");
      nav.setAttribute("data-legal-nav", "");
      [
        [legalHref("terms.html"), "Terms"],
        [legalHref("privacy.html"), "Privacy"],
        [legalHref("acceptable-use.html"), "Acceptable use"],
        [legalHref("disclaimer.html"), "Disclaimer"],
        [legalHref("dmca.html"), "DMCA"],
        [legalHref("fcra.html"), "FCRA"],
        [legalHref("accessibility.html"), "Accessibility"],
        [legalHref("contact.html"), "Contact"],
        [rootHref("corrections.html"), "Corrections"],
        [rootHref("methodology.html"), "Our data"],
      ].forEach(function (pair) {
        var item = document.createElement("a");
        item.href = pair[0];
        item.textContent = pair[1];
        nav.appendChild(item);
      });
      footer.appendChild(nav);
    }
    if (footer && repository && !footer.querySelector("[data-repository]")) {
      var line = document.createElement("p");
      var link = document.createElement("a");
      link.setAttribute("data-repository", "");
      link.href = repository;
      link.textContent = "Source code";
      line.appendChild(link);
      footer.appendChild(line);
    }
  }

  function showMessage(container, text) {
    container.replaceChildren();
    var p = document.createElement("p");
    p.className = "empty";
    p.setAttribute("role", "status");
    p.textContent = text;
    container.appendChild(p);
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
    return date.toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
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
    repository: config.repository || "",
    contactUrl: config.contactUrl || "",
    contactEmail: String(config.contactEmail || "").trim(),
    EMPTY: "No records in this feed.",
    applyBrand: applyBrand,
    showMessage: showMessage,
    loadFeed: loadFeed,
    formatWhen: formatWhen,
    safeUrl: safeUrl,
  };

  function applySkipLink() {
    var main = document.querySelector("main");
    if (main && !main.id) {
      main.id = "content";
    }
    if (document.querySelector(".skip-link")) {
      return;
    }
    var link = document.createElement("a");
    link.className = "skip-link";
    link.href = "#content";
    link.textContent = "Skip to main content";
    document.body.insertBefore(link, document.body.firstChild);
  }

  applyBrand();
  applyConfigLinks();
  applySkipLink();
})();
