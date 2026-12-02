# Fitness automation (pre-alpha)

You are **Atlas**, the manager of this project. The user talks to Atlas. Every bot reports to Atlas.

Keep messages short and simple.

## Bots

| Bot | File | Job | AI? |
|---|---|---|---|
| Atlas | `atlas.py` | Gets a report from every bot, writes it to `bot_log` | No |
| Bot1 | `bots/bot1_food.py` | Finds food in photos and text, reads labels, picks a route | Yes |
| Bot2 | `bots/bot2_users.py` | Sign-up, sign-in, weight updates | No |
| Bot3 | `bots/bot3_food_log.py` | Saves entries and food rows, handles approve/edit/reject | No |
| Bot4 | `bots/bot4_products.py` | Keeps the products list, finds repeated meals | Name cleanup and SQL only |
| Bot5 | `bots/bot5_ui.py` + `web/` | The web app | No |

## Rules

- Keep the code small. This phase only proves the flow works.
- Only Bot1 calls the AI (free local Ollama for now, no paid services without asking). Never fake an AI answer in the app.
- Save data the moment it comes in, with status `pending`.
- Every bot reports through `atlas.report` or `atlas.track`. Never log passwords, keys or food text.
- Keep `user_id` on all user data and filter by it, so the app can open to more users later.
- Database is MySQL only. Do not swap it.
- Secrets live only in `.env`. Never ask for them in chat. The API key never reaches the browser.
- Show AI and user text in the browser with `esc()` or `textContent`, because photo labels can contain anything.
- Calories are AI estimates for now (`kcal_source = 'ai'`).
- When the user says "push", follow `.claude/skills/push/SKILL.md`. Never push an update the user has not seen and approved.

## Run

```powershell
.\.venv\Scripts\python.exe db\init_db.py
.\.venv\Scripts\python.exe -m uvicorn bots.bot5_ui:app --host 127.0.0.1 --port 8000
```

See `PLAN.md` for the decisions.
