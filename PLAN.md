# Pre-alpha plan

Goal: prove the whole flow works end to end.

## Flow

1. The user adds photos, text, or both on the home page.
2. Bot3 saves an `entries` row right away as `pending`.
3. Bot1 sends all photos and text to the AI in one request and gets checked JSON back.
4. Bot3 saves every food item to `daily_food_info`.
5. Bot4 updates `products` from items routed as `product`, and looks for repeated meals.
6. The user approves, edits or rejects the entry in the review section.
7. Every bot reports to Atlas. The Bot Status page shows it all.

## Decisions

- Only Bot1 uses AI. Bot2, Bot3, Bot4 and Bot5 are normal code.
- Atlas is the one manager. At runtime it is a small module that writes to `bot_log`.
- Python, FastAPI, plain HTML with a little JS, MySQL database `fitness`, localhost only.
- One user now, but `user_id` is kept everywhere for later.
- Age is calculated from `birth_date` with `TIMESTAMPDIFF` in the `users_with_age` view, so it is always right.
- No spending for now. Bot1 uses a free local AI in Ollama (`qwen3-vl:4b-instruct`). Photos stay on the laptop.
- Gemini was tried first, but its free plan did not work for this project.
- The local AI gives the weight of one piece and kcal per 100 g. Normal code does the math. A calorie number written in the note or on a label wins.
- `BOT1_MODEL` in `.env` picks the AI. `gemini-*` uses Gemini, `claude-*` uses the paid Claude API, anything else is Ollama.
- If Gemini is used later: the free plan may use what we send to improve Google's products, and people may review it.
- Photos are resized to 1400 px max and saved as JPEG. HEIC is converted.
- `REQUIRE_APPROVAL=true` for the first week. When false, good entries are approved automatically.
- Dates are stored as DATETIME and shown as `HH:mm dd/mm/yyyy`.

## How routes work

- Every item the user logged goes to `daily_food_info`, because it was eaten.
- Items routed `product` (branded or packaged, like Red Bull) also go to Bot4.
- Bot4 rebuilds its counts from rows that are not rejected, so a rejected entry leaves the products list.
- A meal is the same set of 2 or more foods seen in 3 or more entries.

## Small additions to the agreed tables

- `daily_food_info.route` and `food_key`: needed to find products and repeated meals with plain SQL.
- `products.user_id` and `name_key`: keeps products per user and merges name variants.

## Later

- Better calorie source than AI guesses.
- Online hosting and many users. `bot_log` needs a `user_id` before the status page is shared.
- Camera capture on the phone.
