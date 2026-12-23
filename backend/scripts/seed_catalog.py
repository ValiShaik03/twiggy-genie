"""Validate and import only the two official catalogue JSON files."""
import argparse
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

RESTAURANT_FIELDS = (
    "id", "name", "city", "cuisine", "description", "lat", "lng",
    "rating", "open_hours", "is_open", "price_band",
)
DISH_FIELDS = (
    "id", "restaurant_id", "name", "veg_type", "jain_friendly",
    "spice_level", "allergens", "price", "prep_minutes", "rating",
)


def load_catalog(path: Path):
    # Never read intents.json or expose evaluation answers to the application.
    with ZipFile(path) as archive:
        def read(name):
            matches = [n for n in archive.namelist() if n.rsplit("/", 1)[-1] == name]
            if len(matches) != 1:
                raise ValueError(f"Expected exactly one {name}")
            return json.loads(archive.read(matches[0]))
        return read("restaurants.json"), read("dishes.json")


def validate(restaurants, dishes):
    if len(restaurants) != 120 or len(dishes) != 3000:
        raise ValueError("Unexpected dataset counts")
    restaurant_ids = {r["id"] for r in restaurants}
    dish_ids = {d["id"] for d in dishes}
    if restaurant_ids != {f"R{i:03d}" for i in range(1, 121)}:
        raise ValueError("Restaurant IDs are missing, duplicate or unexpected")
    if dish_ids != {f"D{i:04d}" for i in range(1, 3001)}:
        raise ValueError("Dish IDs are missing, duplicate or unexpected")
    per_restaurant = Counter(d["restaurant_id"] for d in dishes)
    if set(per_restaurant) != restaurant_ids or set(per_restaurant.values()) != {25}:
        raise ValueError("Orphan dishes or unexpected menu counts")
    for r in restaurants:
        if set(r) != set(RESTAURANT_FIELDS):
            raise ValueError("Unexpected restaurant field(s)")
    for d in dishes:
        if set(d) != set(DISH_FIELDS):
            raise ValueError("Unexpected dish field(s)")
        if d["veg_type"] not in {"veg", "egg", "nonveg"}:
            raise ValueError("Unexpected veg_type")
        if type(d["spice_level"]) is not int or not 0 <= d["spice_level"] <= 5:
            raise ValueError("Unexpected spice level")
        if not isinstance(d["allergens"], list) or not all(isinstance(a, str) for a in d["allergens"]):
            raise ValueError("Allergen lists must be present and valid")
    print("Source verified: 120 unique restaurants, 3000 unique dishes, 0 orphans")


def import_catalog(restaurants, dishes):
    from app.database import connect

    # The column names are hard-coded above; all values are parameterized.
    def upsert_sql(table, fields):
        names = ", ".join(fields)
        placeholders = ", ".join(["%s"] * len(fields))
        updates = ", ".join(f"{f} = EXCLUDED.{f}" for f in fields if f != "id")
        return f"INSERT INTO twiggy.{table} ({names}) VALUES ({placeholders}) ON CONFLICT (id) DO UPDATE SET {updates}"

    # One transaction: if any insert or verification fails, roll everything back.
    with connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(upsert_sql("restaurants", RESTAURANT_FIELDS),
                            [tuple(r[f] for f in RESTAURANT_FIELDS) for r in restaurants])
            cur.executemany(upsert_sql("dishes", DISH_FIELDS),
                            [tuple(d[f] for f in DISH_FIELDS) for d in dishes])
        actual_r = {r["id"] for r in conn.execute("SELECT id FROM twiggy.restaurants")}
        actual_d = {d["id"] for d in conn.execute("SELECT id FROM twiggy.dishes")}
        orphan_count = conn.execute(
            """SELECT COUNT(*) AS n FROM twiggy.dishes d LEFT JOIN twiggy.restaurants r
               ON d.restaurant_id=r.id WHERE r.id IS NULL"""
        ).fetchone()["n"]
        if actual_r != {r["id"] for r in restaurants} or actual_d != {d["id"] for d in dishes} or orphan_count:
            raise ValueError("Database contains unexpected catalogue rows; import rolled back")
        conn.commit()
    print("Database verified: 120 restaurants, 3000 dishes, 0 orphans")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", required=True, type=Path)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    restaurants, dishes = load_catalog(args.zip)
    validate(restaurants, dishes)
    if not args.check_only:
        import_catalog(restaurants, dishes)


if __name__ == "__main__":
    main()
