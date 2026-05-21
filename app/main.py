from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from app.auth.router import router as auth_router
from app.core.supabase import supabase
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI()
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(auth_router)

@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse(request, "index.html", {})


@app.get("/dashboard")
async def dashboard(request: Request):
    is_expert_comptable = False
    is_accounting_firm = False
    user_meta = {}

    try:
        session = supabase.auth.get_session()
        if session and session.user:
            user_meta = session.user.user_metadata or {}
            activity = (
                user_meta.get("activity_bien")
                or user_meta.get("activity_service")
                or user_meta.get("activity")
                or ""
            )
            activity_normalized = activity.lower().replace(" ", "_").replace("-", "_")
            is_expert_comptable = "expert_comptable" in activity_normalized
            is_accounting_firm = is_expert_comptable
    except Exception:
        pass

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "is_expert_comptable": is_expert_comptable,
            "is_accounting_firm": is_accounting_firm,
            "company_name": user_meta.get("company_name"),
            "activity_label": (
                user_meta.get("activity_bien")
                or user_meta.get("activity_service")
                or user_meta.get("activity")
            ),
        },
    )