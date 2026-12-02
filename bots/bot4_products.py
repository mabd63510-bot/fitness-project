"""Bot4: keeps the products list and finds repeated meals. Plain code and SQL."""
import hashlib
import re

import atlas
import db

SIZE_RE = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:ml|cl|l|kg|gr|g|oz)\b")
ALIASES = {"yoghurt": "yogurt", "yogourt": "yogurt", "coke": "cocacola"}

UPSERT = ("INSERT INTO products (user_id, name, name_key, kcal, unit, type, times_seen) "
          "VALUES (%s, %s, %s, %s, %s, %s, %s) AS new "
          "ON DUPLICATE KEY UPDATE name = new.name, kcal = new.kcal, unit = new.unit, times_seen = new.times_seen")

MEALS_SQL = """
SELECT food_set, MAX(label) AS label, COUNT(*) AS times, ROUND(AVG(total)) AS kcal
FROM (
    SELECT d.entry_id,
           GROUP_CONCAT(DISTINCT d.food_key ORDER BY d.food_key SEPARATOR '+') AS food_set,
           GROUP_CONCAT(DISTINCT d.food ORDER BY d.food SEPARATOR ' + ') AS label,
           COUNT(DISTINCT d.food_key) AS foods,
           SUM(d.kcal) AS total
    FROM daily_food_info d
    JOIN entries e ON e.id = d.entry_id
    WHERE d.user_id = %s AND e.status <> 'rejected'
    GROUP BY d.entry_id
) per_entry
WHERE foods >= 2
GROUP BY food_set
HAVING COUNT(*) >= 3
"""


def normalize(name):
    """Make name variants match: 'Red Bull 250ml', 'redbull', 'RED-BULL'."""
    key = re.sub(r"[\W_]+", "", SIZE_RE.sub(" ", name.lower()))
    if len(key) > 3 and key.endswith("s") and not key.endswith("ss"):
        key = key[:-1]
    return ALIASES.get(key, key)[:191] or name.strip().lower()[:191]


def _per_unit(row):
    """Calories per item when countable, otherwise per 100 g."""
    if row["count"] > 0 or row["grams"] <= 0:
        return "per item", row["kcal"] / max(row["count"], 1)
    return "per 100 g", row["kcal"] / float(row["grams"]) * 100


def _product_rows(cur, user_id):
    cur.execute("SELECT d.food, d.food_key, d.grams, d.`count`, d.kcal "
                "FROM daily_food_info d JOIN entries e ON e.id = d.entry_id "
                "WHERE d.user_id = %s AND d.route = 'product' AND e.status <> 'rejected' "
                "ORDER BY d.id", (user_id,))
    groups = {}
    for row in cur.fetchall():
        groups.setdefault(row["food_key"], []).append(row)

    result = []
    for key, group in groups.items():
        unit = _per_unit(group[-1])[0]  # the newest row decides the unit
        values = [kcal for u, kcal in map(_per_unit, group) if u == unit]
        result.append((user_id, group[-1]["food"], key, round(sum(values) / len(values)),
                       unit, "product", len(group)))
    return result


def _meal_rows(cur, user_id):
    cur.execute(MEALS_SQL, (user_id,))
    return [(user_id, m["label"][:200], hashlib.sha1(m["food_set"].encode()).hexdigest(),
             int(m["kcal"]), "per item", "meal", m["times"]) for m in cur.fetchall()]


def sync(user_id):
    """Rebuild this user's products and meals from entries that are not rejected."""
    with atlas.track("bot4", f"Synced products for user {user_id}"), db.transaction() as cur:
        products = _product_rows(cur, user_id)
        meals = _meal_rows(cur, user_id)
        fresh = products + meals
        if fresh:
            cur.executemany(UPSERT, fresh)
        keep = {(r[5], r[2]) for r in fresh}
        cur.execute("SELECT id, type, name_key FROM products WHERE user_id = %s", (user_id,))
        stale = [r["id"] for r in cur.fetchall() if (r["type"], r["name_key"]) not in keep]
        if stale:
            cur.executemany("DELETE FROM products WHERE id = %s", [(i,) for i in stale])
    return len(products), len(meals)


def list_products(user_id):
    return db.rows("SELECT id, name, kcal, unit, type, times_seen FROM products "
                   "WHERE user_id = %s ORDER BY type DESC, times_seen DESC, name", (user_id,))
