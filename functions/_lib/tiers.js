// Data-based plans. Limits follow published datasets, jurisdictions, and history.
export const PLANS = {
  free: {
    id: "free",
    label: "Free",
    min_age: 18,
    datasets: ["federal", "status", "spending", "awards"],
    history_days: 30,
    state_local_feeds: 1,
    florida_counties: "one",
    watchlists: "browser",
    follows: 25,
    saved_searches: 3,
    requests_per_day: 100,
    burst_per_minute: 20,
    export_rows: 0,
    api_keys: 0,
    email_alerts: false,
    sms_alerts: false,
    webhook_alerts: false,
    bulk_export: false,
    seats: 1,
  },
  pro: {
    id: "pro",
    label: "Pro",
    min_age: 18,
    datasets: ["federal", "status", "spending", "awards", "counties", "florida"],
    history_days: 365,
    state_local_feeds: null,
    florida_counties: "live",
    watchlists: "synced",
    follows: 100,
    saved_searches: 25,
    requests_per_day: 1000,
    burst_per_minute: 40,
    export_rows: 0,
    api_keys: 0,
    email_alerts: true,
    sms_alerts: false,
    webhook_alerts: false,
    bulk_export: false,
    seats: 1,
  },
  business: {
    id: "business",
    label: "Business",
    min_age: 18,
    datasets: ["federal", "status", "spending", "awards", "counties", "florida", "archive"],
    history_days: null,
    state_local_feeds: null,
    florida_counties: "all",
    watchlists: "synced",
    follows: 500,
    saved_searches: 100,
    requests_per_day: 10000,
    burst_per_minute: 80,
    export_rows: 10000,
    api_keys: 0,
    email_alerts: true,
    sms_alerts: false,
    webhook_alerts: true,
    bulk_export: true,
    seats: 10,
  },
};

export const FREE_TIER = PLANS.free;

export function normalizePlan(value) {
  const id = String(value || "free").trim().toLowerCase();
  if (id === "public") {
    return "free";
  }
  return PLANS[id] ? id : "free";
}

export function planById(value) {
  return { ...PLANS[normalizePlan(value)] };
}

export function publicTier() {
  return planById("free");
}

export function catalog() {
  return {
    free: planById("free"),
    pro: planById("pro"),
    business: planById("business"),
  };
}

export function allowsHistory(plan, recordDate, today = new Date()) {
  const limits = planById(plan);
  if (limits.history_days == null) {
    return true;
  }
  const stamp = recordDate instanceof Date ? recordDate : new Date(recordDate);
  if (Number.isNaN(stamp.getTime())) {
    return false;
  }
  const now = today instanceof Date ? today : new Date(today);
  const ageMs = now.getTime() - stamp.getTime();
  return ageMs <= limits.history_days * 24 * 60 * 60 * 1000;
}

export function allowsFeature(plan, feature) {
  const limits = planById(plan);
  switch (feature) {
    case "watchlist_sync":
      return limits.watchlists === "synced";
    case "email_alerts":
      return limits.email_alerts === true;
    case "sms_alerts":
      return false;
    case "webhook_alerts":
      return limits.webhook_alerts === true;
    case "bulk_export":
      return limits.bulk_export === true;
    case "saved_searches":
      return limits.saved_searches > 0;
    case "multi_state":
      return limits.state_local_feeds == null;
    case "live_counties":
      return limits.florida_counties === "live" || limits.florida_counties === "all";
    case "full_history":
      return limits.history_days == null;
    case "workspaces":
      return limits.seats > 1;
    default: {
      const exhaustive = feature;
      return exhaustive ? false : false;
    }
  }
}

export function savedSearchLimit(plan) {
  return planById(plan).saved_searches;
}
