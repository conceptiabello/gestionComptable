from pathlib import Path

from fastapi import APIRouter, Form, Request, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from starlette.status import HTTP_303_SEE_OTHER

from app.core.supabase import supabase

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

router = APIRouter(prefix="/auth", tags=["Auth"])


def get_dashboard_url(user_type: str | None, categories: str | None) -> str:
    if categories:
        cats = [c.strip() for c in categories.split(",") if c.strip()]
        if "bien" in cats and "service" in cats:
            return "/dashboard/mixte"
        if "bien" in cats:
            return "/dashboard/bien"
        if "service" in cats:
            return "/dashboard/service"
    if user_type == "expert_comptable":
        return "/dashboard/expert-comptable"
    return "/dashboard"


@router.get("/signup")
async def signup_page(request: Request):
    try:
        categories_res = supabase.table("enterprise_categories").select("*").execute()
        types_res = supabase.table("enterprise_types").select("*").execute()
        activities_res = supabase.table("activities").select("*").execute()

        entreprise_categories = categories_res.data or []

        types_raw = types_res.data or []
        entreprise_types = []
        for item in types_raw:
            entreprise_types.append(
                {
                    "code": item.get("code") or item.get("id"),
                    "name": item.get("name") or item.get("label") or item.get("title"),
                    "group": item.get("group") or item.get("category") or item.get("type"),
                }
            )

        activities_raw = activities_res.data or []
        activities = []
        for item in activities_raw:
            activities.append(
                {
                    "code": item.get("code") or item.get("id"),
                    "name": item.get("name") or item.get("label") or item.get("title"),
                    "group": item.get("group") or item.get("category") or item.get("type"),
                }
            )

        return templates.TemplateResponse(
            request,
            "signup.html",
            {
                
                "entreprise_categories": entreprise_categories,
                "entreprise_types": entreprise_types,
                "activities": activities,
            },
        )
    except Exception as e:
        return JSONResponse(status_code=500, content={"detail": str(e)})

@router.post("/signup")
async def signup(
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(None),
    password: str = Form(...),
    categories: list[str] = Form([]),
    enterprise_type_bien: str = Form(None),
    enterprise_type_service: str = Form(None),
    activity_bien: str = Form(None),
    activity_service: str = Form(None),
    company_name: str = Form(None),
    rccm: str = Form(None),
    ifu: str = Form(None),
    address: str = Form(None),
):
    try:
        categories_str = ",".join(categories) if categories else None

        data = {
            "first_name": first_name,
            "last_name": last_name,
            "phone": phone,
            "categories": categories_str,
            "enterprise_type_bien": enterprise_type_bien,
            "enterprise_type_service": enterprise_type_service,
            "activity_bien": activity_bien,
            "activity_service": activity_service,
            "company_name": company_name,
            "rccm": rccm,
            "ifu": ifu,
            "address": address,
        }

        res = supabase.auth.sign_up(
            {
                "email": email,
                "password": password,
                "options": {
                    "email_redirect_to": str(request.url_for("signup_confirmation")),
                    "data": data,
                },
            }
        )

        if not res.user:
            raise HTTPException(status_code=400, detail="Impossible de créer le compte")

        return RedirectResponse(
            url="/login?signup=success&check_email=1",
            status_code=HTTP_303_SEE_OTHER,
        )
    except Exception as e:
        return JSONResponse(status_code=400, content={"detail": str(e)})


@router.get("/signup/confirmation", name="signup_confirmation")
async def signup_confirmation():
    return RedirectResponse(url="/login?confirmed=1", status_code=HTTP_303_SEE_OTHER)


@router.post("/login")
async def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
):
    try:
        res = supabase.auth.sign_in_with_password(
            {
                "email": email,
                "password": password,
            }
        )

        if not res.user:
            raise HTTPException(status_code=401, detail="Connexion refusée")

        metadata = res.user.user_metadata or {}
        user_type = metadata.get("user_type")
        categories = metadata.get("categories")

        dashboard_url = get_dashboard_url(user_type, categories)
        return RedirectResponse(url=dashboard_url, status_code=HTTP_303_SEE_OTHER)
    except Exception as e:
        return JSONResponse(status_code=401, content={"detail": str(e)})


@router.get("/logout")
async def logout():
    try:
        supabase.auth.sign_out()
        return RedirectResponse(url="/login?logout=success", status_code=HTTP_303_SEE_OTHER)
    except Exception as e:
        return JSONResponse(status_code=400, content={"detail": str(e)})


@router.post("/forgot-password")
async def forgot_password(email: str = Form(...)):
    try:
        supabase.auth.reset_password_for_email(email)
        return RedirectResponse(url="/login?reset=sent", status_code=HTTP_303_SEE_OTHER)
    except Exception as e:
        return JSONResponse(status_code=400, content={"detail": str(e)})


@router.post("/reset-password")
async def reset_password(
    new_password: str = Form(...),
    confirm_password: str = Form(...),
):
    if new_password != confirm_password:
        return JSONResponse(status_code=400, content={"detail": "Les mots de passe ne correspondent pas"})

    try:
        supabase.auth.update_user({"password": new_password})
        return RedirectResponse(url="/login?reset=done", status_code=HTTP_303_SEE_OTHER)
    except Exception as e:
        return JSONResponse(status_code=400, content={"detail": str(e)})