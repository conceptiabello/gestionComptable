from pathlib import Path
from typing import Any, Optional
import re
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.supabase import supabase

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
_template_response = templates.TemplateResponse


def _template_response_compat(name: str, context: dict[str, Any], status_code: int = 200, **kwargs: Any):
    request = context.get("request")
    return _template_response(request, name, context, status_code=status_code, **kwargs)


templates.TemplateResponse = _template_response_compat

router = APIRouter(tags=["Auth"])

ACCESS_COOKIE = "fintech_access_token"
REFRESH_COOKIE = "fintech_refresh_token"
COOKIE_MAX_AGE = 60 * 60 * 24 * 7
ANONYMOUS_ACCOUNTANT_ID = "anonymous_accountant_uemoa"
AUTHORIZATION_BUCKET = "authorizations"

LEGAL_STATUSES = [
    {"code": "EI", "name": "Entreprise individuelle"},
    {"code": "SARL", "name": "SARL"},
    {"code": "SA", "name": "SA"},
    {"code": "SAS", "name": "SAS"},
    {"code": "ONG", "name": "ONG"},
    {"code": "ASSOCIATION", "name": "Association"},
    {"code": "CABINET", "name": "Cabinet d'expertise comptable"},
    {"code": "AUTRE", "name": "Autre"},
]

ACTIVITIES = [
    {"code": "commerce", "name": "Commerce et distribution"},
    {"code": "services", "name": "Services"},
    {"code": "industrie", "name": "Industrie et production"},
    {"code": "agriculture", "name": "Agriculture et agro-business"},
    {"code": "btp", "name": "BTP et immobilier"},
    {"code": "transport", "name": "Transport et logistique"},
    {"code": "ong", "name": "ONG, projet ou association"},
    {"code": "expertise_comptable", "name": "Expertise comptable"},
    {"code": "autre", "name": "Autre activite"},
]

ACCOUNTANTS = [
    {"id": "cabinet-africa-audit", "name": "Africa Audit & Conseil"},
    {"id": "cabinet-sahel-finance", "name": "Sahel Finance Expertise"},
    {"id": "cabinet-uemoa-experts", "name": "UEMOA Experts Comptables"},
]


def is_strong_password(password: str) -> bool:
    pattern = r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^\w\s]).{8,}$"
    return bool(re.fullmatch(pattern, password or ""))


def _template_context(request: Request, **extra: Any) -> dict[str, Any]:
    base = {
        "request": request,
        "legal_statuses": LEGAL_STATUSES,
        "activities": ACTIVITIES,
        "accountants": ACCOUNTANTS,
    }
    base.update(extra)
    return base


def _metadata_from_user(user: Any) -> dict[str, Any]:
    metadata = getattr(user, "user_metadata", None) or {}
    return metadata if isinstance(metadata, dict) else {}


def _get_user_initials(metadata: dict[str, Any], email: str = "") -> str:
    first = (metadata.get("first_name") or "").strip()
    last = (metadata.get("last_name") or "").strip()
    initials = f"{first[:1]}{last[:1]}".strip()
    if initials:
        return initials.upper()
    return (email[:1] or "F").upper()


def _set_session_cookies(response: RedirectResponse, session: Any) -> RedirectResponse:
    access_token = getattr(session, "access_token", None)
    refresh_token = getattr(session, "refresh_token", None)
    if access_token:
        response.set_cookie(
            ACCESS_COOKIE,
            access_token,
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            secure=False,
            samesite="lax",
        )
    if refresh_token:
        response.set_cookie(
            REFRESH_COOKIE,
            refresh_token,
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            secure=False,
            samesite="lax",
        )
    return response


def _clear_session_cookies(response: RedirectResponse) -> RedirectResponse:
    response.delete_cookie(ACCESS_COOKIE)
    response.delete_cookie(REFRESH_COOKIE)
    return response


async def _current_user(request: Request) -> Any:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Session expiree")
    try:
        auth_user = supabase.auth.get_user(token)
        user = getattr(auth_user, "user", None)
        if not user:
            raise HTTPException(status_code=401, detail="Session invalide")
        return user
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Session invalide") from exc


def _auth_redirect() -> RedirectResponse:
    return RedirectResponse(url="/login?next=dashboard", status_code=303)


def _upload_authorization_file(user_id: str, authorization_file: Optional[UploadFile]) -> Optional[str]:
    if not authorization_file or not authorization_file.filename:
        return None
    extension = Path(authorization_file.filename).suffix.lower()
    safe_extension = extension if extension in {".pdf", ".png", ".jpg", ".jpeg"} else ""
    storage_path = f"{user_id}/{uuid.uuid4()}{safe_extension}"
    supabase.storage.from_(AUTHORIZATION_BUCKET).upload(
        storage_path,
        authorization_file.file.read(),
        {"content-type": authorization_file.content_type or "application/octet-stream"},
    )
    return storage_path


def _accountant_label(accountant_id: str) -> str:
    if accountant_id == ANONYMOUS_ACCOUNTANT_ID:
        return "Expert-comptable anonyme Fintech"
    for accountant in ACCOUNTANTS:
        if accountant["id"] == accountant_id:
            return accountant["name"]
    return "Non renseigne"


@router.get("/signup", response_class=HTMLResponse)
@router.get("/auth/signup", response_class=HTMLResponse)
async def signup_page(request: Request):
    return templates.TemplateResponse("signup.html", _template_context(request))


@router.post("/signup")
@router.post("/auth/signup")
async def signup_submit(
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    phone: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    activity: str = Form(...),
    order_membership_number: Optional[str] = Form(default=None),
    company_name: str = Form(...),
    company_rccm: str = Form(...),
    company_ifu: str = Form(...),
    company_address: str = Form(...),
    country: str = Form(default="Benin"),
    organization_type: str = Form(default="entreprise"),
    legal_status: str = Form(...),
    accounting_mode: str = Form(default="self"),
    accountant_id: Optional[str] = Form(default=None),
    authorization_file: Optional[UploadFile] = File(default=None),
):
    form_values = locals().copy()
    form_values.pop("request", None)
    form_values.pop("password", None)
    form_values.pop("authorization_file", None)

    if not is_strong_password(password):
        return templates.TemplateResponse(
            "signup.html",
            _template_context(
                request,
                error="Le mot de passe doit contenir au moins 8 caracteres, une majuscule, une minuscule, un chiffre et un caractere special.",
                form=form_values,
            ),
            status_code=400,
        )

    is_accounting_firm = activity == "expertise_comptable"
    if is_accounting_firm and not order_membership_number:
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error="Le numero d'appartenance a l'ordre est obligatoire pour un cabinet d'expertise comptable.", form=form_values),
            status_code=400,
        )

    selected_accountant_id = accountant_id if accounting_mode == "supported" else ANONYMOUS_ACCOUNTANT_ID
    if accounting_mode == "supported" and not selected_accountant_id:
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error="Choisissez un expert-comptable pour l'accompagnement.", form=form_values),
            status_code=400,
        )

    metadata = {
        "first_name": first_name.strip(),
        "last_name": last_name.strip(),
        "full_name": f"{first_name.strip()} {last_name.strip()}",
        "phone": phone.strip(),
        "activity": activity,
        "activity_label": next((item["name"] for item in ACTIVITIES if item["code"] == activity), activity),
        "order_membership_number": (order_membership_number or "").strip(),
        "is_accounting_firm": is_accounting_firm,
        "company_name": company_name.strip(),
        "company_rccm": company_rccm.strip(),
        "company_ifu": company_ifu.strip(),
        "company_address": company_address.strip(),
        "country": country.strip(),
        "organization_type": organization_type,
        "legal_status": legal_status,
        "accounting_mode": accounting_mode,
        "wants_accountant_support": accounting_mode == "supported",
        "accountant_id": selected_accountant_id,
        "accountant_label": _accountant_label(selected_accountant_id),
        "account_status": "pending_email_confirmation",
    }

    try:
        response = supabase.auth.sign_up({"email": email, "password": password, "options": {"data": metadata}})
        user = getattr(response, "user", None)
        if not user:
            raise RuntimeError("Impossible de creer le compte Supabase.")

        authorization_path = _upload_authorization_file(user.id, authorization_file) if is_accounting_firm else None
        if authorization_path:
            metadata["authorization_file_path"] = authorization_path
            supabase.auth.admin.update_user_by_id(user.id, {"user_metadata": metadata})

        return templates.TemplateResponse(
            "signup.html",
            _template_context(
                request,
                success="Compte cree. Verifiez votre email pour activer votre compte avant la premiere connexion.",
                form={"email": email},
            ),
            status_code=201,
        )
    except Exception as exc:
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error=f"Erreur lors de l'inscription: {exc}", form=form_values),
            status_code=400,
        )


@router.get("/login", response_class=HTMLResponse)
@router.get("/auth/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.post("/login")
@router.post("/auth/login")
async def login_submit(request: Request, email: str = Form(...), password: str = Form(...)):
    try:
        auth_response = supabase.auth.sign_in_with_password({"email": email, "password": password})
        session = getattr(auth_response, "session", None)
        user = getattr(auth_response, "user", None)
        if not session or not user:
            raise RuntimeError("Identifiants invalides.")
        if getattr(user, "email_confirmed_at", None) is None and getattr(user, "confirmed_at", None) is None:
            return templates.TemplateResponse(
                "login.html",
                {"request": request, "error": "Confirmez d'abord votre email avant de vous connecter.", "email": email},
                status_code=403,
            )
        redirect = RedirectResponse(url="/dashboard", status_code=303)
        return _set_session_cookies(redirect, session)
    except Exception:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Email ou mot de passe incorrect.", "email": email},
            status_code=400,
        )


@router.get("/logout")
@router.get("/auth/logout")
async def logout():
    response = RedirectResponse(url="/login?logout=success", status_code=303)
    return _clear_session_cookies(response)


@router.get("/forgot-password", response_class=HTMLResponse)
@router.get("/auth/forgot-password", response_class=HTMLResponse)
async def forgot_password_page(request: Request):
    return templates.TemplateResponse("forgot_password.html", {"request": request})


@router.post("/forgot-password")
@router.post("/auth/forgot-password")
async def forgot_password_submit(request: Request, email: str = Form(...)):
    try:
        redirect_to = str(request.url_for("reset_password_page"))
        supabase.auth.reset_password_for_email(email, {"redirect_to": redirect_to})
        return templates.TemplateResponse(
            "forgot_password.html",
            {"request": request, "success": "Un lien de reinitialisation a ete envoye si cet email existe.", "email": email},
        )
    except Exception as exc:
        return templates.TemplateResponse(
            "forgot_password.html",
            {"request": request, "error": f"Impossible d'envoyer le lien: {exc}", "email": email},
            status_code=400,
        )


@router.get("/reset-password", response_class=HTMLResponse, name="reset_password_page")
@router.get("/auth/reset-password", response_class=HTMLResponse)
async def reset_password_page(request: Request):
    return templates.TemplateResponse("reset_password.html", {"request": request})


@router.post("/reset-password")
@router.post("/auth/reset-password")
async def reset_password_submit(
    request: Request,
    new_password: str = Form(...),
    confirm_password: str = Form(...),
    access_token: Optional[str] = Form(default=None),
):
    if new_password != confirm_password:
        return templates.TemplateResponse("reset_password.html", {"request": request, "error": "Les mots de passe ne correspondent pas."}, status_code=400)
    if not is_strong_password(new_password):
        return templates.TemplateResponse("reset_password.html", {"request": request, "error": "Choisissez un mot de passe plus solide."}, status_code=400)
    try:
        token = access_token or request.cookies.get(ACCESS_COOKIE)
        if not token:
            raise RuntimeError("Lien de reinitialisation invalide ou expire.")
        auth_user = supabase.auth.get_user(token)
        user = getattr(auth_user, "user", None)
        if not user:
            raise RuntimeError("Utilisateur introuvable.")
        supabase.auth.admin.update_user_by_id(user.id, {"password": new_password})
        response = RedirectResponse(url="/login?reset=success", status_code=303)
        return _clear_session_cookies(response)
    except Exception as exc:
        return templates.TemplateResponse("reset_password.html", {"request": request, "error": str(exc)}, status_code=400)


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    metadata = _metadata_from_user(user)
    company_name = metadata.get("company_name") or "votre entreprise"
    first_name = metadata.get("first_name") or metadata.get("full_name") or "Utilisateur"
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "metadata": metadata,
            "first_name": first_name,
            "company_name": company_name,
            "activity_label": metadata.get("activity_label") or "Entreprise UEMOA",
            "is_accounting_firm": bool(metadata.get("is_accounting_firm")),
            "initials": _get_user_initials(metadata, getattr(user, "email", "")),
            "welcome_message": f"Bienvenue {first_name}, Fintech est la pour vous aider a bien gerer votre {company_name}.",
        },
    )


@router.get("/profile", response_class=HTMLResponse)
@router.get("/dashboard/profile/edit", response_class=HTMLResponse)
async def profile_page(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    metadata = _metadata_from_user(user)
    return templates.TemplateResponse("profile.html", _template_context(request, user=user, metadata=metadata))


@router.post("/profile")
@router.post("/dashboard/profile/edit")
async def profile_submit(
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    phone: str = Form(...),
    company_name: str = Form(...),
    company_rccm: str = Form(...),
    company_ifu: str = Form(...),
    company_address: str = Form(...),
    country: str = Form(...),
    legal_status: str = Form(...),
    activity: str = Form(...),
    accounting_mode: str = Form(...),
    accountant_id: Optional[str] = Form(default=None),
    order_membership_number: Optional[str] = Form(default=None),
):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()

    metadata = _metadata_from_user(user)
    selected_accountant_id = accountant_id if accounting_mode == "supported" else ANONYMOUS_ACCOUNTANT_ID
    is_accounting_firm = activity == "expertise_comptable"
    if accounting_mode == "supported" and not selected_accountant_id:
        return templates.TemplateResponse(
            "profile.html",
            _template_context(request, user=user, metadata=metadata, error="Choisissez un expert-comptable pour l'accompagnement."),
            status_code=400,
        )
    if is_accounting_firm and not order_membership_number:
        return templates.TemplateResponse(
            "profile.html",
            _template_context(request, user=user, metadata=metadata, error="Le numero d'appartenance a l'ordre est obligatoire."),
            status_code=400,
        )

    metadata.update(
        {
            "first_name": first_name.strip(),
            "last_name": last_name.strip(),
            "full_name": f"{first_name.strip()} {last_name.strip()}",
            "phone": phone.strip(),
            "company_name": company_name.strip(),
            "company_rccm": company_rccm.strip(),
            "company_ifu": company_ifu.strip(),
            "company_address": company_address.strip(),
            "country": country.strip(),
            "legal_status": legal_status,
            "activity": activity,
            "activity_label": next((item["name"] for item in ACTIVITIES if item["code"] == activity), activity),
            "accounting_mode": accounting_mode,
            "wants_accountant_support": accounting_mode == "supported",
            "accountant_id": selected_accountant_id,
            "accountant_label": _accountant_label(selected_accountant_id),
            "is_accounting_firm": is_accounting_firm,
            "order_membership_number": (order_membership_number or "").strip(),
        }
    )
    try:
        supabase.auth.admin.update_user_by_id(user.id, {"user_metadata": metadata})
        return templates.TemplateResponse("profile.html", _template_context(request, user=user, metadata=metadata, success="Profil mis a jour."))
    except Exception as exc:
        return templates.TemplateResponse("profile.html", _template_context(request, user=user, metadata=metadata, error=f"Mise a jour impossible: {exc}"), status_code=400)


@router.get("/auth/me")
async def me(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    return {"id": user.id, "email": getattr(user, "email", None), "metadata": _metadata_from_user(user)}


