(function (root) {
  function key(item) {
    if (!item || typeof item !== "object") {
      return "";
    }
    var identifier = String(item.identifier || item.documentNumber || item.citation || "").trim().toLowerCase();
    if (identifier) {
      return "id:" + identifier;
    }
    var url = String(item.url || item.href || "").trim().toLowerCase();
    if (url) {
      return "url:" + url;
    }
    var id = String(item.id || "").trim().toLowerCase();
    if (id) {
      return "rec:" + id;
    }
    return "td:" + String(item.title || "").trim().toLowerCase() + "|" + String(item.date || "").slice(0, 10);
  }

  function unique(items) {
    var seen = Object.create(null);
    var out = [];
    (items || []).forEach(function (item) {
      var stamp = key(item);
      if (!stamp || seen[stamp]) {
        return;
      }
      seen[stamp] = true;
      out.push(item);
    });
    return out;
  }

  root.CivicDedupe = { key: key, unique: unique };
})(typeof window !== "undefined" ? window : globalThis);
