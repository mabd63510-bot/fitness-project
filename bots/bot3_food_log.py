"""Bot3: saves entries and food rows, and handles approve/edit/reject. No AI."""
import json

import atlas
import db
from bots.bot4_products import normalize

INSERT_FOOD = ("INSERT INTO daily_food_info "
               "(entry_id, user_id, food, food_key, grams, `count`, kcal, kcal_source, route, logged_at) "
               "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)")


def _food_row(entry_id, user_id, item, source, logged_at):
    food = item["food"].strip()[:200]
    return (entry_id, user_id, food, normalize(food), item["grams"], item["count"],
            item["kcal"], source, item["route"], logged_at)


def create_entry(user_id, text, image_paths):
    """Save the raw entry right away as pending."""
    with atlas.track("bot3", f"Saved new pending entry for user {user_id}"):
        return db.run("INSERT INTO entries (user_id, text, image_paths) VALUES (%s, %s, %s)",
                      (user_id, text or None, json.dumps(image_paths)))


def get_entry(user_id, entry_id):
    entry = db.one("SELECT * FROM entries WHERE id = %s AND user_id = %s", (entry_id, user_id))
    if entry:
        entry["image_paths"] = json.loads(entry["image_paths"])
    return entry


def save_items(user_id, entry_id, items, raw_output):
    """Save Bot1's result once. Returns False if this entry already has one."""
    with atlas.track("bot3", f"Saved {len(items)} food rows for entry {entry_id}") as run, db.transaction() as cur:
        changed = cur.execute("UPDATE entries SET raw_ai_output = %s "
                              "WHERE id = %s AND user_id = %s AND raw_ai_output IS NULL",
                              (raw_output, entry_id, user_id))
        if not changed:
            run.update(status="warn", message=f"Entry {entry_id} already has food rows")
            return False
        cur.execute("SELECT created_at FROM entries WHERE id = %s", (entry_id,))
        logged_at = cur.fetchone()["created_at"]
        if items:
            cur.executemany(INSERT_FOOD, [_food_row(entry_id, user_id, i, "ai", logged_at) for i in items])
    return True


def set_status(user_id, entry_id, status):
    """Approve or reject a pending entry. Returns False if it is not pending."""
    with atlas.track("bot3", f"Entry {entry_id} set to {status}") as run, db.transaction() as cur:
        changed = bool(cur.execute("UPDATE entries SET status = %s "
                                   "WHERE id = %s AND user_id = %s AND status = 'pending'",
                                   (status, entry_id, user_id)))
        if not changed:
            run.update(status="warn", message=f"Entry {entry_id} is not pending")
        return changed


def edit_entry(user_id, entry_id, items):
    """Replace a pending entry's food rows with the user's version."""
    with atlas.track("bot3", f"Entry {entry_id} edited") as run, db.transaction() as cur:
        if not cur.execute("UPDATE entries SET status = 'edited' "
                           "WHERE id = %s AND user_id = %s AND status = 'pending'", (entry_id, user_id)):
            run.update(status="warn", message=f"Entry {entry_id} is not pending")
            return False
        cur.execute("SELECT created_at FROM entries WHERE id = %s", (entry_id,))
        logged_at = cur.fetchone()["created_at"]
        cur.execute("SELECT id, kcal, kcal_source FROM daily_food_info WHERE entry_id = %s", (entry_id,))
        old = {r["id"]: r for r in cur.fetchall()}
        cur.execute("DELETE FROM daily_food_info WHERE entry_id = %s", (entry_id,))
        for item in items:
            before = old.get(item.get("id"))
            source = before["kcal_source"] if before and before["kcal"] == item["kcal"] else "user"
            cur.execute(INSERT_FOOD, _food_row(entry_id, user_id, item, source, logged_at))
    return True


def list_entries(user_id, status="pending", limit=20):
    entries = db.rows("SELECT id, text, image_paths, raw_ai_output IS NOT NULL AS has_ai, status, created_at "
                      "FROM entries WHERE user_id = %s AND status = %s ORDER BY id DESC LIMIT %s",
                      (user_id, status, limit))
    for entry in entries:
        entry["image_count"] = len(json.loads(entry.pop("image_paths")))
        entry["has_ai"] = bool(entry["has_ai"])
        entry["items"] = db.rows("SELECT id, food, grams, `count`, kcal, kcal_source, route, logged_at "
                                 "FROM daily_food_info WHERE entry_id = %s ORDER BY id", (entry["id"],))
    return entries


def get_day(user_id, day=None):
    """Food for one day (today if none is given). Food waiting for review is shown but not counted."""
    day = day or db.one("SELECT CURDATE() AS today")["today"]
    items = db.rows("SELECT d.food, d.grams, d.`count`, d.kcal, d.kcal_source, d.logged_at, e.status "
                    "FROM daily_food_info d JOIN entries e ON e.id = d.entry_id "
                    "WHERE d.user_id = %s AND e.status <> 'rejected' "
                    "AND d.logged_at >= %s AND d.logged_at < DATE_ADD(%s, INTERVAL 1 DAY) "
                    "ORDER BY d.logged_at, d.id", (user_id, day, day))
    waiting = sum(i["kcal"] for i in items if i["status"] == "pending")
    return {"day": day, "items": items, "kcal": sum(i["kcal"] for i in items) - waiting, "waiting_kcal": waiting}


def history(user_id, before=None, limit=14):
    """Days that have food, newest first. `more` says if there are older days."""
    days = db.rows("SELECT DATE(d.logged_at) AS day FROM daily_food_info d JOIN entries e ON e.id = d.entry_id "
                   "WHERE d.user_id = %s AND e.status <> 'rejected' AND d.logged_at < %s "
                   "GROUP BY day ORDER BY day DESC LIMIT %s", (user_id, before or "9999-12-31", limit + 1))
    return {"days": [get_day(user_id, r["day"]) for r in days[:limit]], "more": len(days) > limit}
