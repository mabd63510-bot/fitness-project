"""Atlas: the manager every bot reports to."""
import sys
from contextlib import contextmanager

import db

BOTS = ["atlas", "bot1", "bot2", "bot3", "bot4", "bot5"]
BOT_NAMES = {
    "atlas": "Atlas (manager)", "bot1": "Bot1 (food AI)", "bot2": "Bot2 (users)",
    "bot3": "Bot3 (food log)", "bot4": "Bot4 (products)", "bot5": "Bot5 (web UI)",
}


def report(bot, status, message):
    """Save a report. A logging problem must never break the app."""
    try:
        db.run("INSERT INTO bot_log (bot, status, message) VALUES (%s, %s, %s)",
               (bot, status, str(message)[:500]))
    except Exception as e:
        print(f"[atlas] could not save report from {bot}: {type(e).__name__}", file=sys.stderr)


@contextmanager
def track(bot, action):
    """Report when the block ends. The block can change the result through `run`."""
    run = {"status": "ok", "message": action}
    try:
        yield run
    except Exception as e:
        report(bot, "error", f"{action} failed: {type(e).__name__}: {e}")
        raise
    report(bot, run["status"], run["message"])


def status():
    """Latest runs and latest error for every bot."""
    result = []
    for bot in BOTS:
        recent = db.rows("SELECT status, message, created_at FROM bot_log "
                         "WHERE bot = %s ORDER BY id DESC LIMIT 5", (bot,))
        error = db.one("SELECT message, created_at FROM bot_log "
                       "WHERE bot = %s AND status = 'error' ORDER BY id DESC LIMIT 1", (bot,))
        result.append({"bot": bot, "name": BOT_NAMES[bot], "recent": recent, "last_error": error})
    return result
