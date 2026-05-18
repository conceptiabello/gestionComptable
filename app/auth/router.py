from fastapi import APIRouter, Form, Request, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from starlette.status import HTTP_303_SEE_OTHER
from app.core.supabase import supabase

router = APIRouter(prefix="/auth", tags=["Auth"])

def get_dashboard_url(user_type: str | None, activity_type: str | None, legal_form: str | None) -> str:
    if activity_type == "bien" and legal_form:
        return "/dashboard/bien"
    if activity_type == "service" and legal_form:
        return "/dashboard/service"
    if activity_type == "bien_service":
        return "/dashboard/mixte"
    if user_type == "expert_comptable":
        return "/dashboard/expert-comptable"
    return "/dashboard"

@router.post("/signup")
async def signup(
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(None),
    password: str = Form(...),
    user_type: str = Form(...),
    activity_type: str = Form(None),
    legal_form: str = Form(None),
    wants_accountant_support: str = Form("no"),
    accountant_id: str = Form(None),
):
    try:
        res = supabase.auth.sign_up(
            {
                "email": email,
                "password": password,
                "options": {
                    "email_redirect_to": str(request.url_for("signup_confirmation")),
                    "data": {
                        "first_name": first_name,
                        "last_name": last_name,
                        "phone": phone,
                        "user_type": user_type,
                        "activity_type": activity_type,
                        "legal_form": legal_form,
                        "wants_accountant_support": wants_accountant_support,
                        "accountant_id": accountant_id,
                    },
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
        activity_type = metadata.get("activity_type")
        legal_form = metadata.get("legal_form")

        dashboard_url = get_dashboard_url(user_type, activity_type, legal_form)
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