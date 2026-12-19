(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.CivicHighlight = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  var BILL = new RegExp(
    "\\b(H\\.?\\s*J\\.?\\s*Res\\.?|S\\.?\\s*J\\.?\\s*Res\\.?|" +
      "H\\.?\\s*Con\\.?\\s*Res\\.?|S\\.?\\s*Con\\.?\\s*Res\\.?|" +
      "H\\.?\\s*Res\\.?|S\\.?\\s*Res\\.?|H\\.?\\s*R\\.?|S\\.)\\s*(\\d{1,5})\\b",
    "gi"
  );
  var SKIP = /^(A|SCRIPT|STYLE|TEXTAREA|INPUT|NOSCRIPT|BUTTON|CODE|PRE|SELECT|OPTION)$/;

  function billKey(raw) {
    var compact = String(raw || "").toLowerCase().replace(/[^a-z0-9]/g, "");
    var match = compact.match(/^(hr|hjres|sjres|hconres|sconres|hres|sres|s)(\d+)$/);
    if (!match) {
      return null;
    }
    return match[1] + match[2];
  }

  function findSpans(text, indexes) {
    var bills = (indexes && indexes.bills) || {};
    var officials = (indexes && indexes.officials) || [];
    var found = [];
    BILL.lastIndex = 0;
    var match;
    while ((match = BILL.exec(text))) {
      if (/^S\./i.test(match[0]) && /U\.\s*$/i.test(text.slice(0, match.index))) {
        continue;
      }
      var key = billKey(match[0]);
      var record = key && bills[key];
      if (!record) {
        continue;
      }
      found.push({
        start: match.index,
        end: match.index + match[0].length,
        href: record.href,
        label: match[0],
      });
    }
    officials.forEach(function (official) {
      if (!official || !official.name || official.name.length < 5) {
        return;
      }
      var pattern = new RegExp(
        "(^|[^A-Za-z0-9])" + escapeRegExp(official.name) + "(?![A-Za-z0-9])",
        "g"
      );
      var nameMatch;
      while ((nameMatch = pattern.exec(text))) {
        var start = nameMatch.index + nameMatch[1].length;
        found.push({
          start: start,
          end: start + official.name.length,
          href: official.href,
          label: official.name,
        });
      }
    });
    found.sort(function (a, b) {
      return a.start - b.start || b.end - a.end;
    });
    var kept = [];
    var cursor = -1;
    found.forEach(function (span) {
      if (span.start < cursor) {
        return;
      }
      kept.push(span);
      cursor = span.end;
    });
    return kept;
  }

  function shouldSkip(tagName) {
    return SKIP.test(String(tagName || ""));
  }

  function escapeRegExp(value) {
    return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  return { billKey: billKey, findSpans: findSpans, shouldSkip: shouldSkip };
});
