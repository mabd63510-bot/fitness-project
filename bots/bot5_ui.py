"""Bot5: the web app. Serves the pages and connects the bots."""
import uuid
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Optional

import pymysql
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from PIL import UnidentifiedImageError
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

import atlas
import config
from bots import bot1_food as bot1
from bots import bot2_users as bot2
from bots import bot3_food_log as bot3
from bots import bot4_products as bot4

WEB = config.ROOT / "web"
MAX_PHOTOS = 10
MAX_PHOTO_BYTES = 15 * 1024 * 1024
MAX_TEXT = 2000


@asynccontextmanager
async def lifespan(_app):
    atlas.report("atlas", "ok", "Atlas is online")
    atlas.report("bot5", "ok", "Web app started")
    yield


app = FastAPI(title="Fitness pre-alpha", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SessionMiddleware, secret_key=config.SESSION_SECRET, same_site="lax", max_age=14 * 24 * 3600)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.mount("/static", StaticFiles(directory=WEB), name="static")


class SignUp(BaseModel):
    name: str
    email: str
    password: str
    birth_date: date
    start_weight: float


class SignIn(BaseModel):
    email: str
    password: str


class Weight(BaseModel):
    weight: float


class EditItem(bot1.FoodItem):
    id: Optional[int] = None


class EditBody(BaseModel):
    items: list[EditItem]


@app.exception_handler(bot2.UserError)
async def user_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(pymysql.err.OperationalError)
async def database_error(_request, _exc):
    return JSONResponse({"detail": "Database is not connected. Check the MySQL settings in .env."}, status_code=503)


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    atlas.report("bot5", "error", f"{request.method} {request.url.path}: {type(exc).__name__}")
    return JSONResponse({"detail": "Something went wrong. Check the Bot Status page."}, status_code=500)


def signed_in_id(request):
    """The signed-in user's id, or None. Forgets a sign-in whose user does not exist in this database."""
    user_id = request.session.get("user_id")
    if user_id and not bot2.get_user(user_id):
        request.session.clear()
        return None
    return user_id


def current_user(request: Request):
    user_id = signed_in_id(request)
    if not user_id:
        raise HTTPException(401, "Please sign in.")
    return user_id


def clean(value):
    """Make database values ready for JSON and the display format."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, Decimal):
        return float(value)
    if hasattr(value, "strftime") and hasattr(value, "hour"):
        return value.strftime("%H:%M %d/%m/%Y")
    return value


def page(request, name):
    if not signed_in_id(request):
        return RedirectResponse("/signin", status_code=303)
    return FileResponse(WEB / name)


@app.get("/")
def home(request: Request):
    return page(request, "home.html")


@app.get("/history")
def history_page(request: Request):
    return page(request, "history.html")


@app.get("/products")
def products_page(request: Request):
    return page(request, "products.html")


@app.get("/status")
def status_page(request: Request):
    return page(request, "status.html")


@app.get("/signin")
def signin_page(request: Request):
    if signed_in_id(request):
        return RedirectResponse("/", status_code=303)
    return FileResponse(WEB / "signin.html")


@app.post("/api/signup")
def signup(body: SignUp, request: Request):
    user_id = bot2.sign_up(body.name, body.email, body.password, body.birth_date, body.start_weight)
    request.session.clear()
    request.session["user_id"] = user_id
    return {"ok": True}


@app.post("/api/signin")
def signin(body: SignIn, request: Request):
    user_id = bot2.sign_in(body.email, body.password)
    request.session.clear()
    request.session["user_id"] = user_id
    return {"ok": True}


@app.post("/api/signout")
def signout(request: Request):
    request.session.clear()
    return {"ok": True}


@app.get("/api/me")
def me(user_id: int = Depends(current_user)):
    return clean({**bot2.get_user(user_id), "require_approval": config.REQUIRE_APPROVAL})


@app.post("/api/weight")
def weight(body: Weight, user_id: int = Depends(current_user)):
    bot2.update_weight(user_id, body.weight)
    return {"ok": True}


def save_photos(user_id, files):
    """Check every photo first, then write them all to disk."""
    if len(files) > MAX_PHOTOS:
        raise bot2.UserError(f"You can add up to {MAX_PHOTOS} photos.")
    photos = []
    for upload in files:
        raw = upload.file.read(MAX_PHOTO_BYTES + 1)
        if len(raw) > MAX_PHOTO_BYTES:
            raise bot2.UserError("Each photo must be under 15 MB.")
        try:
            photos.append(bot1.prepare_image(raw))
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
            raise bot2.UserError("One of the files is not a photo we can read.")
    folder = config.UPLOAD_DIR / str(user_id)
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for photo in photos:
        path = folder / f"{uuid.uuid4().hex}.jpg"
        path.write_bytes(photo)
        paths.append(path.relative_to(config.ROOT).as_posix())
    return paths


def run_pipeline(user_id, entry_id):
    """Bot1 -> Bot3 -> Bot4. The entry is already saved, so a failure loses nothing."""
    entry = bot3.get_entry(user_id, entry_id)
    try:
        items, raw = bot1.detect(entry["image_paths"], entry["text"])
    except bot1.Bot1Error as e:
        return {"entry_id": entry_id, "saved": True, "ai_error": str(e), "items": 0}
    if not bot3.save_items(user_id, entry_id, items, raw):
        return {"entry_id": entry_id, "saved": True, "items": 0}
    if items and not config.REQUIRE_APPROVAL:
        bot3.set_status(user_id, entry_id, "approved")
    sync_products(user_id)
    return {"entry_id": entry_id, "saved": True, "items": len(items)}


def sync_products(user_id):
    """Food rows are already safe, so a Bot4 problem is reported and does not stop the user."""
    try:
        bot4.sync(user_id)
    except Exception:
        pass  # atlas.track already logged it for the status page


@app.post("/api/entries")
def create_entry(text: str = Form(""), files: list[UploadFile] = File(default=[]),
                 user_id: int = Depends(current_user)):
    text = text.strip()
    files = [f for f in files if f.filename]
    if not files and not text:
        raise bot2.UserError("Add a photo or write what you ate.")
    if len(text) > MAX_TEXT:
        raise bot2.UserError(f"Text must be under {MAX_TEXT} characters.")
    paths = save_photos(user_id, files)
    entry_id = bot3.create_entry(user_id, text, paths)
    return run_pipeline(user_id, entry_id)


@app.get("/api/entries")
def entries(user_id: int = Depends(current_user)):
    return clean(bot3.list_entries(user_id))


@app.get("/api/entries/{entry_id}/images/{index}")
def entry_image(entry_id: int, index: int, user_id: int = Depends(current_user)):
    entry = bot3.get_entry(user_id, entry_id)
    if not entry or not 0 <= index < len(entry["image_paths"]):
        raise HTTPException(404, "Photo not found.")
    return FileResponse(config.ROOT / entry["image_paths"][index], media_type="image/jpeg")


@app.post("/api/entries/{entry_id}/retry")
def retry_entry(entry_id: int, user_id: int = Depends(current_user)):
    entry = bot3.get_entry(user_id, entry_id)
    if not entry or entry["status"] != "pending" or entry["raw_ai_output"] is not None:
        raise HTTPException(409, "This entry cannot be retried.")
    return run_pipeline(user_id, entry_id)


def finish_review(user_id, entry_id, changed):
    if not changed:
        raise HTTPException(409, "This entry is not pending any more.")
    sync_products(user_id)
    return {"ok": True}


@app.post("/api/entries/{entry_id}/approve")
def approve(entry_id: int, user_id: int = Depends(current_user)):
    return finish_review(user_id, entry_id, bot3.set_status(user_id, entry_id, "approved"))


@app.post("/api/entries/{entry_id}/reject")
def reject(entry_id: int, user_id: int = Depends(current_user)):
    return finish_review(user_id, entry_id, bot3.set_status(user_id, entry_id, "rejected"))


@app.post("/api/entries/{entry_id}/edit")
def edit(entry_id: int, body: EditBody, user_id: int = Depends(current_user)):
    items = [i.model_dump() for i in body.items]
    return finish_review(user_id, entry_id, bot3.edit_entry(user_id, entry_id, items))


@app.get("/api/day")
def day_food(day: Optional[date] = None, user_id: int = Depends(current_user)):
    return clean(bot3.get_day(user_id, day))


@app.get("/api/history")
def food_history(before: Optional[date] = None, user_id: int = Depends(current_user)):
    return clean(bot3.history(user_id, before))


@app.get("/api/products")
def products(user_id: int = Depends(current_user)):
    return clean(bot4.list_products(user_id))


@app.get("/api/status")
def bot_status(_user_id: int = Depends(current_user)):
    return clean(atlas.status())
