(function () {
  var PLANS = {
    free: {
      id: "free",
      label: "Free",
      history_days: 30,
      state_local_feeds: 1,
      florida_counties: "one",
      watchlists: "browser",
      saved_searches: 3,
      email_alerts: false,
      sms_alerts: false,
      webhook_alerts: false,
      bulk_export: false,
      seats: 1,
    },
    pro: {
      id: "pro",
      label: "Pro",
      history_days: 365,
      state_local_feeds: null,
      florida_counties: "live",
      watchlists: "synced",
      saved_searches: 25,
      email_alerts: true,
      sms_alerts: false,
      webhook_alerts: false,
      bulk_export: false,
      seats: 1,
    },
    business: {
      id: "business",
      label: "Business",
      history_days: null,
      state_local_feeds: null,
      florida_counties: "all",
      watchlists: "synced",
      saved_searches: 100,
      email_alerts: true,
      sms_alerts: false,
      webhook_alerts: true,
      bulk_export: true,
      seats: 10,
    },
  };

  function normalize(value) {
    var id = String(value || "free").toLowerCase();
    if (id === "public") {
      return "free";
    }
    return PLANS[id] ? id : "free";
  }

  function plan(value) {
    var id = normalize(value);
    var src = PLANS[id];
    var copy = {};
    Object.keys(src).forEach(function (key) {
      copy[key] = src[key];
    });
    return copy;
  }

  function allows(planId, feature) {
    var limits = plan(planId);
    if (feature === "watchlist_sync") {
      return limits.watchlists === "synced";
    }
    if (feature === "email_alerts") {
      return limits.email_alerts === true;
    }
    if (feature === "sms_alerts") {
      return false;
    }
    if (feature === "webhook_alerts") {
      return limits.webhook_alerts === true;
    }
    if (feature === "bulk_export") {
      return limits.bulk_export === true;
    }
    if (feature === "saved_searches") {
      return limits.saved_searches > 0;
    }
    if (feature === "multi_state") {
      return limits.state_local_feeds == null;
    }
    if (feature === "live_counties") {
      return limits.florida_counties === "live" || limits.florida_counties === "all";
    }
    if (feature === "full_history") {
      return limits.history_days == null;
    }
    if (feature === "workspaces") {
      return limits.seats > 1;
    }
    return false;
  }

  function withinHistory(planId, recordDate, today) {
    var limits = plan(planId);
    if (limits.history_days == null) {
      return true;
    }
    var stamp = new Date(recordDate);
    var now = today ? new Date(today) : new Date();
    if (isNaN(stamp.getTime())) {
      return false;
    }
    return now.getTime() - stamp.getTime() <= limits.history_days * 24 * 60 * 60 * 1000;
  }

  window.CivicTiers = {
    plans: PLANS,
    plan: plan,
    allows: allows,
    withinHistory: withinHistory,
    catalog: function () {
      return { free: plan("free"), pro: plan("pro"), business: plan("business") };
    },
  };
})();
