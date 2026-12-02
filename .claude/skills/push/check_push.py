"""Safety check before a push. Looks at every file Git would publish. Never prints a secret."""
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[3]
BLOCKED_NAMES = (".env", ".env.*", "*password*", "*apikey*", "*api key*", "*.pem", "*.key")
BLOCKED_FOLDERS = ("uploads", ".venv")
SECRET_SETTINGS = ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "MYSQL_PASSWORD", "SESSION_SECRET")
KEY_SHAPE = re.compile(rb"AIza[0-9A-Za-z_\-]{30,}|sk-ant-[0-9A-Za-z_\-]{10,}|gh[pousr]_[0-9A-Za-z]{30,}|"
                       rb"github_pat_[0-9A-Za-z_]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout


def main():
    problems = []
    secrets = [v.encode() for k, v in dotenv_values(ROOT / ".env").items() if k in SECRET_SETTINGS and v and len(v) >= 6]
    names = [n for n in git("ls-files", "-z").decode().split("\0") if n]
    for name in names:
        path = Path(name)
        blocked = any(fnmatch.fnmatch(path.name.lower(), p) for p in BLOCKED_NAMES) and path.name != ".env.example"
        if blocked or path.parts[0] in BLOCKED_FOLDERS:
            problems.append(f"{name}: this file must stay private")
            continue
        content = git("show", f":{name}")
        if any(s in content for s in secrets):
            problems.append(f"{name}: contains a secret from .env")
        elif KEY_SHAPE.search(content):
            problems.append(f"{name}: contains something that looks like a key")
    if not git("config", "user.email").decode().strip().endswith("@users.noreply.github.com"):
        problems.append("Git email: your real email would be public. Use the GitHub noreply email.")
    if problems:
        print("STOP. Do not push:")
        print("\n".join(f"- {p}" for p in problems))
        sys.exit(1)
    print(f"Safe to push: {len(names)} files checked.")


if __name__ == "__main__":
    main()
