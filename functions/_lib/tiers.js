// Free public tier. Limits follow published datasets and request caps.
export const FREE_TIER = {
  id: "public",
  min_age: 18,
  datasets: ["federal", "status", "spending", "awards"],
  history_days: 14,
  follows: 25,
  saved_searches: 5,
  requests_per_day: 100,
  burst_per_minute: 20,
  export_rows: 0,
  api_keys: 0,
};

export function publicTier() {
  return { ...FREE_TIER, datasets: [...FREE_TIER.datasets] };
}
