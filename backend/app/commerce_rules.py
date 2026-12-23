"""Pure guardrails, estimated ETA and simulated status; no LLM or database."""
from math import asin, ceil, cos, radians, sin, sqrt

from .schemas import ALIASES

KNOWN_ALLERGENS = frozenset({"peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"})
# Approximate deterministic simulation origins, not inferred user locations.
CITY_CENTRES = {
    "Bengaluru": (12.9716, 77.5946), "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090), "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707), "Pune": (18.5204, 73.8567),
}
TRAVEL_KMPH = 25
MIN_TRAVEL_MINUTES = 5
HIGH_VALUE_THRESHOLD = 2000
CONFIRMATION_TTL_SECONDS = 300


def allergen_labels(values):
    normalized = {v.strip().lower().replace(" ", "_").replace("-", "_") for v in values}
    return {ALIASES.get(v, v) for v in normalized}


def diet_allows(diet, dish):
    kind = dish["veg_type"]
    if diet == "jain":
        return kind == "veg" and dish["jain_friendly"] is True
    if diet == "veg":
        return kind == "veg"
    if diet == "eggetarian":
        return kind in {"veg", "egg"}
    return diet == "nonveg" and kind in {"veg", "egg", "nonveg"}


def compatibility(profile, row):
    errors = []
    if row["city"] != profile["city"]:
        errors.append("Restaurant is outside the delivery city")
    if row["is_open"] is not True:
        errors.append("Restaurant is closed")
    if not diet_allows(profile["diet"], row):
        errors.append("Dish conflicts with dietary profile")
    # Unknown requested or catalogue labels are unsafe to interpret.
    requested = allergen_labels(profile["allergens"])
    labelled = row.get("allergens")
    if requested - KNOWN_ALLERGENS:
        errors.append("Requested allergen cannot be verified from catalogue")
    if labelled is None:
        errors.append("Dish allergen metadata is missing")
    else:
        present = allergen_labels(labelled)
        if present - KNOWN_ALLERGENS:
            errors.append("Dish allergen metadata is unverified")
        # Egg-containing dishes must not slip through incomplete egg labels.
        if row["veg_type"] == "egg":
            present.add("egg")
        conflicts = requested & present
        if conflicts:
            errors.append("Allergen conflict: " + ", ".join(sorted(conflicts)))
    return errors


def delivery_origin(profile):
    lat, lng = profile.get("delivery_lat"), profile.get("delivery_lng")
    if lat is not None and lng is not None:
        return (lat, lng), "delivery_coordinates"
    return CITY_CENTRES[profile["city"]], "city_centre_fallback"


def distance_km(a, b):
    lat1, lng1, lat2, lng2 = map(radians, (*a, *b))
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lng2-lng1)/2)**2
    return 6371 * 2 * asin(sqrt(min(1.0, max(0.0, h))))


def estimate(profile, row):
    origin, source = delivery_origin(profile)
    km = distance_km(origin, (row["lat"], row["lng"]))
    travel = max(MIN_TRAVEL_MINUTES, ceil(km / TRAVEL_KMPH * 60))
    return {"distance_km": round(km, 2), "eta_minutes": row["prep_minutes"] + travel,
            "eta_origin": source, "eta_estimated": True}


def simulated_status(elapsed_seconds):
    # Time is accelerated for demo only. ETA is a separate estimate.
    if elapsed_seconds >= 180:
        return "DELIVERED"
    if elapsed_seconds >= 120:
        return "OUT_FOR_DELIVERY"
    if elapsed_seconds >= 60:
        return "PREPARING"
    if elapsed_seconds >= 30:
        return "ACCEPTED"
    return "PLACED"
