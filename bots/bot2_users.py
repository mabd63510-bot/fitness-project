"""Bot2: sign-up, sign-in and weight updates. No AI."""
import re
from datetime import date

import bcrypt
import pymysql

import atlas
import db

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserError(Exception):
    """A problem with a message that is safe to show the user."""


def _check_weight(weight):
    if not 20 <= weight <= 500:
        raise UserError("Weight must be between 20 and 500 kg.")


def sign_up(name, email, password, birth_date, start_weight):
    name, email = name.strip(), email.strip().lower()
    if not 1 <= len(name) <= 100:
        raise UserError("Please enter your name.")
    if not EMAIL_RE.match(email) or len(email) > 255:
        raise UserError("Please enter a valid email.")
    if not 8 <= len(password.encode()) <= 72:
        raise UserError("Password must be 8 to 72 characters.")
    if not date(1900, 1, 1) <= birth_date < date.today():
        raise UserError("Please enter a real birth date.")
    _check_weight(start_weight)

    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    try:
        with db.transaction() as cur:
            cur.execute("INSERT INTO users (name, email, password_hash, birth_date, start_weight, current_weight) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (name, email, password_hash, birth_date, start_weight, start_weight))
            user_id = cur.lastrowid
            cur.execute("INSERT INTO weight_log (user_id, weight) VALUES (%s, %s)", (user_id, start_weight))
    except pymysql.err.IntegrityError:
        atlas.report("bot2", "warn", "Sign-up blocked: email already used")
        raise UserError("This email already has an account.")
    atlas.report("bot2", "ok", f"New user {user_id} signed up")
    return user_id


def sign_in(email, password):
    user = db.one("SELECT id, password_hash FROM users WHERE email = %s", (email.strip().lower(),))
    encoded = password.encode()
    if not user or len(encoded) > 72 or not bcrypt.checkpw(encoded, user["password_hash"].encode()):
        atlas.report("bot2", "warn", "Failed sign-in")
        raise UserError("Wrong email or password.")
    atlas.report("bot2", "ok", f"User {user['id']} signed in")
    return user["id"]


def get_user(user_id):
    return db.one("SELECT id, name, age, start_weight, current_weight FROM users_with_age WHERE id = %s",
                  (user_id,))


def update_weight(user_id, weight):
    _check_weight(weight)
    with atlas.track("bot2", f"Weight updated for user {user_id}"), db.transaction() as cur:
        cur.execute("UPDATE users SET current_weight = %s WHERE id = %s", (weight, user_id))
        cur.execute("INSERT INTO weight_log (user_id, weight) VALUES (%s, %s)", (user_id, weight))
