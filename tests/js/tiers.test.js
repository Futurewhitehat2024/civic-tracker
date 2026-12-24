import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const source = fs.readFileSync(path.join(root, "docs/js/tiers.js"), "utf8");
const context = { window: {} };
vm.runInNewContext(source, context);
const tiers = context.window.CivicTiers;

test("free plan is browser watchlists and 30-day history", () => {
  const free = tiers.plan("free");
  assert.equal(free.history_days, 30);
  assert.equal(free.watchlists, "browser");
  assert.equal(tiers.allows("free", "email_alerts"), false);
  assert.equal(tiers.allows("free", "bulk_export"), false);
});

test("pro plan unlocks synced watchlists and email alerts", () => {
  assert.equal(tiers.allows("pro", "watchlist_sync"), true);
  assert.equal(tiers.allows("pro", "email_alerts"), true);
  assert.equal(tiers.allows("pro", "live_counties"), true);
  assert.equal(tiers.plan("pro").history_days, 365);
});

test("business plan unlocks export and workspaces while sms stays off", () => {
  assert.equal(tiers.allows("business", "bulk_export"), true);
  assert.equal(tiers.allows("business", "webhook_alerts"), true);
  assert.equal(tiers.allows("business", "workspaces"), true);
  assert.equal(tiers.allows("business", "sms_alerts"), false);
  assert.equal(tiers.withinHistory("free", "2020-01-01", "2026-12-24"), false);
  assert.equal(tiers.withinHistory("business", "2020-01-01", "2026-12-24"), true);
});
