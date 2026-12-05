(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.CivicSearch = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  var BILL_FORMS = [
    [/\bh\.?\s*j\.?\s*res\.?\s*(?=\d)/g, "hjres "],
    [/\bs\.?\s*j\.?\s*res\.?\s*(?=\d)/g, "sjres "],
    [/\bh\.?\s*con\.?\s*res\.?\s*(?=\d)/g, "hconres "],
    [/\bs\.?\s*con\.?\s*res\.?\s*(?=\d)/g, "sconres "],
    [/\bh\.?\s*res\.?\s*(?=\d)/g, "hres "],
    [/\bs\.?\s*res\.?\s*(?=\d)/g, "sres "],
    [/\bh\.?\s*r\.?\s*(?=\d)/g, "hr "],
    [/\bs\.\s*(?=\d)/g, "s "],
  ];

  function tokenize(text) {
    var normalized = String(text || "").toLowerCase();
    BILL_FORMS.forEach(function (form) {
      form[0].lastIndex = 0;
      normalized = normalized.replace(form[0], form[1]);
    });
    return normalized.match(/[a-z0-9]+/g) || [];
  }

  function postings(terms, token, prefix) {
    if (!prefix) {
      return terms[token] || [];
    }
    var found = [];
    Object.keys(terms).forEach(function (key) {
      if (key.indexOf(token) === 0) {
        found = found.concat(terms[key]);
      }
    });
    return found;
  }

  function intersect(lists) {
    var counts = Object.create(null);
    lists.forEach(function (list) {
      var seen = Object.create(null);
      list.forEach(function (id) {
        if (seen[id]) {
          return;
        }
        seen[id] = true;
        counts[id] = (counts[id] || 0) + 1;
      });
    });
    var need = lists.length;
    var ids = [];
    Object.keys(counts).forEach(function (id) {
      if (counts[id] === need) {
        ids.push(Number(id));
      }
    });
    ids.sort(function (a, b) {
      return a - b;
    });
    return ids;
  }

  function search(index, query, limit) {
    var cap = limit || 50;
    var tokens = tokenize(query);
    if (!tokens.length || !index || !Array.isArray(index.docs)) {
      return [];
    }
    var terms = index.terms || {};
    var lists = tokens.map(function (token, position) {
      var prefix = position === tokens.length - 1 && token.length >= 2;
      return postings(terms, token, prefix);
    });
    return intersect(lists)
      .slice(0, cap)
      .map(function (id) {
        return index.docs[id];
      })
      .filter(Boolean);
  }

  return { tokenize: tokenize, search: search };
});
