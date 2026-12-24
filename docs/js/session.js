(function () {
  var TOKEN = "gw-access-token";
  var ACCOUNT = "gw-account";
  var WATCH = "gw-watchlist";
  var ALERTS = "gw-alerts";
  var SEARCHES = "gw-saved-searches";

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

  function token() {
    try {
      return localStorage.getItem(TOKEN) || "";
    } catch (err) {
      return "";
    }
  }

  function setToken(value) {
    try {
      if (value) {
        localStorage.setItem(TOKEN, value);
      } else {
        localStorage.removeItem(TOKEN);
      }
    } catch (err) {
      /* Ignore blocked storage. */
    }
  }

  function headers() {
    var out = { Accept: "application/json", "Content-Type": "application/json" };
    if (token()) {
      out.Authorization = "Bearer " + token();
    }
    return out;
  }

  function api(path, options) {
    var opts = options || {};
    return fetch(path, {
      method: opts.method || "GET",
      headers: headers(),
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    }).then(function (response) {
      return response.json().then(function (payload) {
        return { ok: response.ok, status: response.status, body: payload };
      }).catch(function () {
        return { ok: response.ok, status: response.status, body: {} };
      });
    }).catch(function () {
      return { ok: false, status: 0, body: { error: "account store is not configured" } };
    });
  }

  function localAccount() {
    return read(ACCOUNT, null);
  }

  function saveLocalAccount(profile) {
    write(ACCOUNT, profile);
  }

  function hosted() {
    return api("/api/auth").then(function (result) {
      return Boolean(result.ok && result.body && result.body.configured);
    });
  }

  function currentPlan() {
    var account = localAccount();
    return (account && account.plan) || "free";
  }

  window.CivicSession = {
    token: token,
    setToken: setToken,
    api: api,
    hosted: hosted,
    localAccount: localAccount,
    saveLocalAccount: saveLocalAccount,
    currentPlan: currentPlan,
    watchlist: function () {
      var rows = read(WATCH, []);
      return Array.isArray(rows) ? rows : [];
    },
    saveWatchlist: function (rows) {
      write(WATCH, rows);
    },
    alerts: function () {
      var prefs = read(ALERTS, null);
      if (!prefs || typeof prefs !== "object") {
        return {
          rules: true,
          bills: true,
          awards: true,
          counties: true,
          deadlines: true,
          email_enabled: false,
          sms_enabled: false,
          cadence: "daily",
        };
      }
      return prefs;
    },
    saveAlerts: function (prefs) {
      write(ALERTS, prefs);
    },
    searches: function () {
      var rows = read(SEARCHES, []);
      return Array.isArray(rows) ? rows : [];
    },
    saveSearches: function (rows) {
      write(SEARCHES, rows);
    },
    keys: { ACCOUNT: ACCOUNT, WATCH: WATCH, ALERTS: ALERTS, SEARCHES: SEARCHES },
  };
})();
