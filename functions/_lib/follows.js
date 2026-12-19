const KINDS = new Set([
  "official",
  "bill",
  "topic",
  "agency",
  "company",
  "county",
  "address_radius",
  "deadline",
  "forecast",
  "source",
]);

const ALIASES = {
  keyword: "topic",
  keywords: "topic",
  address: "address_radius",
  radius: "address_radius",
};

const PROHIBITED = {
  donor: "Individual donor follows are not allowed.",
  donors: "Individual donor follows are not allowed.",
  contributor: "Individual donor follows are not allowed.",
  fec: "Individual donor follows are not allowed.",
  fec_donor: "Individual donor follows are not allowed.",
  individual_donor: "Individual donor follows are not allowed.",
  person: "Follows are limited to officials, candidates, and organizations.",
  people: "Follows are limited to officials, candidates, and organizations.",
  private_individual: "Follows are limited to officials, candidates, and organizations.",
  trade: "Congressional stock-trade follows are not allowed.",
  trades: "Congressional stock-trade follows are not allowed.",
  ticker: "Congressional stock-trade follows are not allowed.",
};

const BLOCKED_SOURCES = new Set(["house-ptr", "senate-efd"]);

export function parseFollowKind(value) {
  const key = String(value || "")
    .trim()
    .toLowerCase()
    .replace(/[-\s]+/g, "_");
  if (PROHIBITED[key]) {
    const error = new Error(PROHIBITED[key]);
    error.status = 400;
    throw error;
  }
  const kind = ALIASES[key] || key;
  if (!KINDS.has(kind)) {
    const error = new Error("unknown follow kind");
    error.status = 400;
    throw error;
  }
  return kind;
}

export function validateFollow(input) {
  const kind = parseFollowKind(input.kind);
  const target = String(input.target_id || "").trim();
  if (kind === "address_radius") {
    const latitude = Number(input.latitude);
    const longitude = Number(input.longitude);
    const radius = Number(input.radius_miles);
    if (![latitude, longitude, radius].every(Number.isFinite)) {
      const error = new Error("an address follow needs a latitude, longitude, and radius");
      error.status = 400;
      throw error;
    }
    if (latitude < -90 || latitude > 90 || longitude < -180 || longitude > 180) {
      const error = new Error("coordinates are out of range");
      error.status = 400;
      throw error;
    }
    if (!(radius > 0 && radius <= 100)) {
      const error = new Error("radius must be greater than 0 and at most 100 miles");
      error.status = 400;
      throw error;
    }
    return {
      kind,
      target_id: target || "saved-location",
      label: "Saved location",
      latitude,
      longitude,
      radius_miles: radius,
    };
  }
  if (kind === "source" && BLOCKED_SOURCES.has(target)) {
    const error = new Error("Congressional stock-trade sources are not followed.");
    error.status = 400;
    throw error;
  }
  if (target.length < 2) {
    const error = new Error("follow target is too short");
    error.status = 400;
    throw error;
  }
  if (["topic", "agency", "company", "county"].includes(kind) && target.length < 3) {
    const error = new Error("keyword follows need at least 3 characters");
    error.status = 400;
    throw error;
  }
  return {
    kind,
    target_id: target,
    label: String(input.label || target).trim() || target,
  };
}
