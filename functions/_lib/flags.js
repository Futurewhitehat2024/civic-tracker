// Keep in lockstep with platform/flags/production.json.
export const PRODUCTION_FLAGS = {
  "money.spending": true,
  "money.awards": true,
  "money.rates": true,
  "alerts.email": false,
  "alerts.sms": false,
  "alerts.push": false,
  "alerts.forecasts": false,
  "alerts.ledger": false,
  "alerts.preference_center": false,
};

export function flagEnabled(name) {
  return PRODUCTION_FLAGS[name] === true;
}

export function alertsEnabled() {
  return (
    flagEnabled("alerts.email") ||
    flagEnabled("alerts.sms") ||
    flagEnabled("alerts.push") ||
    flagEnabled("alerts.preference_center")
  );
}
