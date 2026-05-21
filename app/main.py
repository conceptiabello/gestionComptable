from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from app.auth.router import router as auth_router
from app.core.supabase import supabase
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI()
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(auth_router)


def _is_expert_comptable(user_metadata: dict) -> bool:
    if user_metadata.get("user_type") == "expert_comptable":
        return True
    for key in ("activity", "activity_bien", "activity_service"):
        val = str(user_metadata.get(key, "")).lower()
        if "expert" in val and "comptable" in val:
            return True
    return False


@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse(request, "index.html", {})


@app.get("/dashboard")
async def dashboard(request: Request):
    is_expert = False
    user_metadata = {}
    try:
        user_res = supabase.auth.get_user()
        if user_res and user_res.user:
            user_metadata = user_res.user.user_metadata or {}
            is_expert = _is_expert_comptable(user_metadata)
    except Exception:
        pass

    return templates.TemplateResponse(request, "dashboard.html", {
        "is_expert_comptable": is_expert,
        "is_accounting_firm": is_expert,
        "company_name": user_metadata.get("company_name"),
        "activity_label": user_metadata.get("activity"),
    })