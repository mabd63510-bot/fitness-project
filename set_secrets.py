"""Opens a small window to save your Gemini API key and MySQL login to .env.

Run: .\\.venv\\Scripts\\python.exe set_secrets.py
"""
import tkinter as tk
from pathlib import Path

import pymysql
from dotenv import dotenv_values, set_key

import config

ENV = Path(__file__).resolve().parent / ".env"
WRONG_LOGIN = 1045


def has_saved_key(env=ENV):
    return len(dotenv_values(env).get("GEMINI_API_KEY") or "") >= 30


def save_settings(key, user, password, env=ENV):
    """Test the MySQL login, then save. Returns (ok, message for the user)."""
    key, user = key.strip(), user.strip() or "root"
    password = password or dotenv_values(env).get("MYSQL_PASSWORD") or ""
    if key and len(key) < 30:
        return False, "That Gemini key looks too short. Copy the whole key."
    if not key and not has_saved_key(env):
        return False, "Please paste your Gemini API key."
    try:
        pymysql.connect(host=config.MYSQL["host"], port=config.MYSQL["port"], user=user, password=password).close()
    except pymysql.err.OperationalError as e:
        if e.args[0] == WRONG_LOGIN:
            return False, "MySQL said the username or password is wrong. Tick 'Show password' to check it."
        return False, f"Could not reach MySQL (error {e.args[0]}). Check that it is running."
    if key:
        set_key(env, "GEMINI_API_KEY", key, quote_mode="always")
    set_key(env, "MYSQL_USER", user, quote_mode="never")
    set_key(env, "MYSQL_PASSWORD", password, quote_mode="always")
    return True, "Saved. MySQL login works. Go back to Claude and say done."


def build_window():
    root = tk.Tk()
    root.title("Fitness setup")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    key_label = "Gemini API key (saved, leave empty to keep)" if has_saved_key() else "Gemini API key"
    key = tk.Entry(root, width=45, show="*")
    user = tk.Entry(root, width=45)
    user.insert(0, dotenv_values(ENV).get("MYSQL_USER") or "root")
    password = tk.Entry(root, width=45, show="*")
    password_label = "MySQL password (saved, leave empty to keep)" if dotenv_values(ENV).get("MYSQL_PASSWORD") else "MySQL password"
    for row, (label, entry) in enumerate(((key_label, key), ("MySQL username", user), (password_label, password))):
        tk.Label(root, text=label).grid(row=row, column=0, sticky="w", padx=10, pady=6)
        entry.grid(row=row, column=1, padx=10, pady=6)

    shown = tk.BooleanVar()
    tk.Checkbutton(root, text="Show password", variable=shown,
                   command=lambda: password.config(show="" if shown.get() else "*")).grid(row=3, column=1, sticky="w", padx=6)
    status = tk.Label(root, text="", wraplength=420, justify="left")
    status.grid(row=4, column=0, columnspan=2, sticky="w", padx=10)

    def save(_event=None):
        ok, message = save_settings(key.get(), user.get(), password.get())
        status.config(text=message, fg="#177a55" if ok else "#b3372f")
        if ok:
            print(message)
            root.after(2500, root.destroy)

    tk.Button(root, text="Test and save", command=save).grid(row=5, column=1, sticky="e", padx=10, pady=10)
    root.bind("<Return>", save)
    key.focus_force()
    return root


if __name__ == "__main__":
    build_window().mainloop()
