from pathlib import Path
from typing import Any, Optional
import re
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import logging

from app.core.supabase import supabase
from app.services.ai_engine import ai_engine

logger = logging.getLogger("uvicorn.error")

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
DOCUMENTS_BUCKET = "documents"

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
    {"code": "commerce", "name": "Commerce et distribution", "category": "bien"},
    {"code": "services", "name": "Services", "category": "service"},
    {"code": "industrie", "name": "Industrie et production", "category": "bien"},
    {"code": "agriculture", "name": "Agriculture et agro-business", "category": "bien"},
    {"code": "btp", "name": "BTP et immobilier", "category": "bien"},
    {"code": "transport", "name": "Transport et logistique", "category": "service"},
    {"code": "ong", "name": "ONG, projet ou association", "category": "service"},
    {"code": "expertise_comptable", "name": "Expertise comptable", "category": "expertise"},
    {"code": "autre", "name": "Autre activite", "category": "service"},
]

ROLE_LABELS = {
    "comptable": "Comptable",
    "gestionnaire_piece": "Gestionnaire de pièce justificative",
    "auditeur_interne": "Auditeur financier (interne)",
    "auditeur_externe": "Auditeur financier (externe)",
    "ingenieure_it": "Ingénieur IT",
    "gestionnaire_stock": "Gestionnaire de stock",
    "chef_de_mission": "Chef de mission",
    "commissaire_au_compte": "Commissaire aux comptes",
    "tresorier": "Trésorier",
    "rh": "Ressources Humaines"
}

def get_available_roles(activity_code: str, wants_support: bool = False):
    # Trouver la catégorie d'activité
    activity = next((a for a in ACTIVITIES if a["code"] == activity_code), None)
    category = activity["category"] if activity else "service"
    
    # Rôles de base (communs à tous)
    roles = [
        {"code": "comptable", "label": ROLE_LABELS["comptable"]},
        {"code": "gestionnaire_piece", "label": ROLE_LABELS["gestionnaire_piece"]},
        {"code": "auditeur_interne", "label": ROLE_LABELS["auditeur_interne"]},
        {"code": "ingenieure_it", "label": ROLE_LABELS["ingenieure_it"]},
        {"code": "tresorier", "label": ROLE_LABELS["tresorier"]},
    ]
    
    # Auditeur externe seulement si accompagné par un cabinet
    if wants_support:
        roles.append({"code": "auditeur_externe", "label": ROLE_LABELS["auditeur_externe"]})
    
    # Rôles spécifiques "Bien"
    if category == "bien":
        roles.append({"code": "gestionnaire_stock", "label": ROLE_LABELS["gestionnaire_stock"]})
        
    # Rôles spécifiques "Expertise"
    if category == "expertise":
        roles.append({"code": "chef_de_mission", "label": ROLE_LABELS["chef_de_mission"]})
        roles.append({"code": "commissaire_au_compte", "label": ROLE_LABELS["commissaire_au_compte"]})
        
    return roles

COUNTRIES = [
    {"code": "benin", "name": "Bénin"},
    {"code": "burkina_faso", "name": "Burkina Faso"},
    {"code": "cote_ivoire", "name": "Côte d'Ivoire"},
    {"code": "guinee_bissau", "name": "Guinée-Bissau"},
    {"code": "mali", "name": "Mali"},
    {"code": "niger", "name": "Niger"},
    {"code": "senegal", "name": "Sénégal"},
    {"code": "togo", "name": "Togo"},
]

ACCOUNTANTS = [
    {"id": "cabinet-africa-audit", "name": "Africa Audit & Conseil"},
    {"id": "cabinet-sahel-finance", "name": "Sahel Finance Expertise"},
    {"id": "cabinet-uemoa-experts", "name": "UEMOA Experts Comptables"},
]


def is_strong_password(password: str) -> bool:
    pattern = r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^\w\s]).{8,}$"
    return bool(re.fullmatch(pattern, password or ""))


def validate_ifu(ifu: str, country_code: str) -> bool:
    ifu = ifu.strip()
    if country_code == "benin":
        # Bénin : 13 chiffres
        return bool(re.fullmatch(r"^\d{13}$", ifu))
    elif country_code == "cote_ivoire":
        # CI : Souvent 7 chiffres + 1 clé (ex: 0123456A) ou format NIF 10 chiffres
        return bool(re.fullmatch(r"^\d{7,10}[A-Z]?$", ifu.upper()))
    elif country_code == "senegal":
        # Sénégal : NINEA 7 à 9 chiffres
        return bool(re.fullmatch(r"^\d{7,10}$", ifu))
    elif country_code == "togo":
        # Togo : NIF 10 chiffres
        return bool(re.fullmatch(r"^\d{10}$", ifu))
    # Autres pays UEMOA (Burkina, Mali, Niger, Guinée-B) : Format générique 7-15 caractères
    return bool(re.fullmatch(r"^[A-Z0-9]{7,15}$", ifu.upper()))


def validate_rccm(rccm: str, country_code: str) -> bool:
    rccm = rccm.strip().upper()
    if country_code == "benin":
        # Bénin : RB/COT/24/B/12345
        return bool(re.fullmatch(r"^[A-Z]{2}/[A-Z]{3}/\d{2}/[A-Z]/\d+$", rccm))
    elif country_code == "cote_ivoire":
        # CI : CI-ABJ-03-2024-B12-12345
        return bool(re.fullmatch(r"^CI-[A-Z]{3}-\d{2}-\d{4}-[A-Z]\d+-\d+$", rccm))
    # Format OHADA générique (souvent Pays-Ville-Année-Type-Numéro)
    return len(rccm) >= 8 and "/" in rccm or "-" in rccm


def _get_activity_category(activity_code: str) -> str:
    activity = next((a for a in ACTIVITIES if a["code"] == activity_code), None)
    return activity["category"] if activity else "service"


def _template_context(request: Request, **extra: Any) -> dict[str, Any]:
    base = {
        "request": request,
        "legal_statuses": LEGAL_STATUSES,
        "activities": ACTIVITIES,
        "countries": COUNTRIES,
        "accountants": ACCOUNTANTS,
        "role_labels": ROLE_LABELS,
    }
    base.update(extra)
    
    # Ajouter la catégorie si l'activité est présente dans metadata
    metadata = extra.get("metadata")
    if metadata and metadata.get("activity"):
        base["activity_category"] = _get_activity_category(metadata["activity"])
    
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
    company_phone: str = Form(...),
    company_rccm: str = Form(...),
    company_ifu: str = Form(...),
    company_address: str = Form(...),
    country: str = Form(default="benin"),
    organization_type: str = Form(default="entreprise"),
    legal_status: str = Form(...),
    accounting_mode: str = Form(default="self"),
    accountant_id: Optional[str] = Form(default=None),
    justificatif_file: UploadFile = File(...),
    authorization_file: Optional[UploadFile] = File(default=None),
):
    form_values = locals().copy()
    form_values.pop("request", None)
    form_values.pop("password", None)
    form_values.pop("justificatif_file", None)
    form_values.pop("authorization_file", None)

    if not is_strong_password(password):
        logger.info(f"DEBUG: Password strength validation failed for email: {email}")
        return templates.TemplateResponse(
            "signup.html",
            _template_context(
                request,
                error="Le mot de passe doit contenir au moins 8 caracteres, une majuscule, une minuscule, un chiffre et un caractere special.",
                form=form_values,
            ),
            status_code=400,
        )

    # Stratégie 1 : Validation des formats IFU et RCCM (UEMOA)
    if not validate_ifu(company_ifu, country):
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error=f"Le format de l'IFU/NIF est invalide pour le pays sélectionné.", form=form_values),
            status_code=400,
        )
    
    if not validate_rccm(company_rccm, country):
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error=f"Le format du RCCM est invalide pour le pays sélectionné.", form=form_values),
            status_code=400,
        )

    # Stratégie 2 : Justificatif obligatoire pour toutes les entreprises
    if not justificatif_file or not justificatif_file.filename:
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error="Veuillez uploader un justificatif d'existence (IFU ou RCCM).", form=form_values),
            status_code=400,
        )

    # NOUVEAU : Appel au Cœur Cognitif (IA) pour vérifier l'authenticité des pièces d'inscription
    auth_ok, auth_error, ai_metadata = await ai_engine.verify_kyb_documents(
        country=country,
        ifu=company_ifu,
        rccm=company_rccm,
        justificatif_content=await justificatif_file.read(),
        justificatif_type=justificatif_file.content_type,
        authorization_content=await authorization_file.read() if authorization_file and authorization_file.filename else None,
        authorization_type=authorization_file.content_type if authorization_file and authorization_file.filename else None,
        order_number=order_membership_number
    )
    
    # Ajout des métadonnées IA pour l'admin
    metadata["ai_verification_details"] = ai_metadata
    
    # Reset file pointers for upload later
    await justificatif_file.seek(0)
    if authorization_file and authorization_file.filename:
        await authorization_file.seek(0)
    
    if not auth_ok:
        logger.warning(f"IA Rejet Inscription : {auth_error} pour l'email {email}")
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error=f"Échec de validation IA : {auth_error}", form=form_values),
            status_code=400,
        )

    is_accounting_firm = activity == "expertise_comptable"
    if is_accounting_firm and not order_membership_number:
        print(f"DEBUG: Missing order_membership_number for accounting firm: {email}")
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error="Le numero d'appartenance a l'ordre est obligatoire pour un cabinet d'expertise comptable.", form=form_values),
            status_code=400,
        )

    selected_accountant_id = accountant_id if accounting_mode == "supported" else ANONYMOUS_ACCOUNTANT_ID
    if accounting_mode == "supported" and not selected_accountant_id:
        print(f"DEBUG: Missing accountant_id for supported mode: {email}")
        return templates.TemplateResponse(
            "signup.html",
            _template_context(request, error="Choisissez un expert-comptable pour l'accompagnement.", form=form_values),
            status_code=400,
        )

    company_id = str(uuid.uuid4())
    metadata = {
        "user_role": "admin",
        "company_id": company_id,
        "first_name": first_name.strip(),
        "last_name": last_name.strip(),
        "full_name": f"{first_name.strip()} {last_name.strip()}",
        "phone": phone.strip(),
        "activity": activity,
        "activity_label": next((item["name"] for item in ACTIVITIES if item["code"] == activity), activity),
        "order_membership_number": (order_membership_number or "").strip(),
        "is_accounting_firm": is_accounting_firm,
        "company_name": company_name.strip(),
        "company_phone": company_phone.strip(),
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
        "account_status": "pending_verification",
    }

    try:
        logger.info(f"Tentative d'inscription pour : {email}")
        response = supabase.auth.sign_up({"email": email, "password": password, "options": {"data": metadata}})
        user = getattr(response, "user", None)
        if not user:
            logger.error(f"Echec creation utilisateur (pas de user dans la réponse) : {email}")
            raise RuntimeError("Impossible de creer le compte Supabase.")

        logger.info(f"Compte cree avec succes. ID: {user.id}")
        
        # Stratégie 2 : Upload du justificatif d'existence (Obligatoire pour tous)
        justificatif_path = _upload_authorization_file(user.id, justificatif_file)
        if justificatif_path:
            logger.info(f"Justificatif existence uploade : {justificatif_path}")
            metadata["justificatif_file_path"] = justificatif_path

        # Upload de l'autorisation d'ouverture (Seulement pour les cabinets)
        if is_accounting_firm and authorization_file:
            auth_path = _upload_authorization_file(user.id, authorization_file)
            if auth_path:
                logger.info(f"Autorisation cabinet uploade : {auth_path}")
                metadata["authorization_file_path"] = auth_path
        
        # Mise à jour finale des métadonnées sur Supabase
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
        logger.error(f"ERREUR d'inscription pour {email} : {str(exc)}")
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
    except Exception as exc:
        logger.error(f"Erreur de connexion pour {email} : {str(exc)}")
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
        return templates.TemplateResponse(
            "reset_password.html",
            {"request": request, "error": "Les mots de passe ne correspondent pas.", "token": access_token},
            status_code=400,
        )
    if not is_strong_password(new_password):
        return templates.TemplateResponse(
            "reset_password.html",
            {"request": request, "error": "Choisissez un mot de passe plus solide (8+ caractères, majuscule, minuscule, chiffre, spécial).", "token": access_token},
            status_code=400,
        )
    try:
        token = access_token or request.cookies.get(ACCESS_COOKIE)
        if not token:
            logger.error("Tentative de réinitialisation sans token.")
            raise RuntimeError("Lien de reinitialisation invalide ou expire.")
        
        # On utilise le client avec le token pour mettre à jour le mot de passe
        # Supabase permet de mettre à jour l'utilisateur actuel si un token est fourni
        auth_user = supabase.auth.get_user(token)
        user = getattr(auth_user, "user", None)
        if not user:
            logger.error("Token invalide ou utilisateur non trouvé.")
            raise RuntimeError("Utilisateur introuvable ou session expirée.")
        
        supabase.auth.admin.update_user_by_id(user.id, {"password": new_password})
        logger.info(f"Mot de passe mis à jour pour l'utilisateur : {user.id}")
        
        response = RedirectResponse(url="/login?reset=success", status_code=303)
        return _clear_session_cookies(response)
    except Exception as exc:
        logger.error(f"Erreur lors de la mise à jour du mot de passe : {str(exc)}")
        return templates.TemplateResponse(
            "reset_password.html",
            {"request": request, "error": f"Erreur : {str(exc)}", "token": access_token},
            status_code=400,
        )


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
    company_phone: str = Form(...),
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
        "company_phone": company_phone.strip(),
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


@router.get("/dashboard/entreprises", response_class=HTMLResponse)
async def entreprises_page(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    metadata = _metadata_from_user(user)
    if metadata.get("activity") != "expertise_comptable":
        return RedirectResponse(url="/dashboard", status_code=303)
        
    return templates.TemplateResponse(
        "entreprises.html", 
        _template_context(request, user=user, metadata=metadata)
    )


@router.get("/dashboard/equipe", response_class=HTMLResponse)
async def equipe_page(request: Request, error: Optional[str] = None, success: Optional[str] = None):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    admin_metadata = _metadata_from_user(user)
    if admin_metadata.get("user_role") != "admin":
        return RedirectResponse(url="/dashboard", status_code=303)
    
    company_id = admin_metadata.get("company_id")
    
    # Pour lister les employés, on cherche les utilisateurs ayant le même company_id
    employees = []
    try:
        all_users_res = supabase.auth.admin.list_users()
        # On extrait la liste des utilisateurs de la réponse (dépend de la version du SDK)
        # Souvent c'est juste l'objet itérable lui-même
        for u in all_users_res:
            meta = getattr(u, "user_metadata", {}) or {}
            if meta.get("company_id") == company_id and meta.get("user_role") == "employee":
                employees.append(u)
    except Exception as exc:
        logger.error(f"Erreur lors de la récupération des employés : {exc}")
        if "User not allowed" in str(exc):
            error = "Accès refusé. La clé Service Role est nécessaire pour lister les employés."

    available_roles = get_available_roles(
        admin_metadata.get("activity"), 
        wants_support=admin_metadata.get("wants_accountant_support", False)
    )

    return templates.TemplateResponse(
        "equipe.html", 
        _template_context(request, user=user, metadata=admin_metadata, employees=employees, available_roles=available_roles, error=error, success=success)
    )


@router.post("/dashboard/equipe/add")
async def add_employee(
    request: Request,
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    role: str = Form(...),
    password: str = Form(...),
):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    admin_metadata = _metadata_from_user(user)
    company_id = admin_metadata.get("company_id")
    
    employee_metadata = {
        "user_role": "employee",
        "company_id": company_id,
        "first_name": first_name.strip(),
        "last_name": last_name.strip(),
        "full_name": f"{first_name.strip()} {last_name.strip()}",
        "role_code": role,
        "role_label": ROLE_LABELS.get(role, "Employé"),
        "company_name": admin_metadata.get("company_name"),
        "activity_label": admin_metadata.get("activity_label"),
        "activity": admin_metadata.get("activity"),
    }
    
    try:
        # Vérification si la clé Service Role est configurée
        import os
        if not os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
            logger.error("ERREUR : SUPABASE_SERVICE_ROLE_KEY manquante dans le fichier .env")
            return templates.TemplateResponse(
                "equipe.html", 
                _template_context(request, user=user, metadata=admin_metadata, error="Configuration serveur incomplète : Clé Service Role manquante."),
                status_code=500
            )

        # Création de l'utilisateur par l'admin (sans confirmation email nécessaire pour le test)
        supabase.auth.admin.create_user({
            "email": email,
            "password": password,
            "email_confirm": True,
            "user_metadata": employee_metadata
        })
        logger.info(f"Accès employé créé : {email} par l'admin {user.id}")
        return templates.TemplateResponse(
            "equipe.html", 
            _template_context(request, user=user, metadata=admin_metadata, success=f"Accès créé avec succès pour {first_name}."),
            status_code=201
        )
    except Exception as exc:
        logger.error(f"Erreur création employé : {exc}")
        error_msg = str(exc)
        if "User not allowed" in error_msg:
            error_msg = "Accès refusé par Supabase. Vérifiez que votre clé SUPABASE_SERVICE_ROLE_KEY est correcte."
        return templates.TemplateResponse(
            "equipe.html", 
            _template_context(request, user=user, metadata=admin_metadata, error=f"Erreur : {error_msg}"),
            status_code=400
        )


@router.post("/dashboard/equipe/toggle-status")
async def toggle_employee_status(
    request: Request,
    employee_id: str = Form(...),
):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    admin_metadata = _metadata_from_user(user)
    if admin_metadata.get("user_role") != "admin":
        return RedirectResponse(url="/dashboard", status_code=303)

    try:
        # Récupérer l'employé actuel
        emp_res = supabase.auth.admin.get_user_by_id(employee_id)
        emp = emp_res.user
        if not emp:
            raise RuntimeError("Employé introuvable.")
        
        current_metadata = getattr(emp, "user_metadata", {}) or {}
        is_suspended = current_metadata.get("suspended", False)
        
        # Inverser le statut de suspension
        new_metadata = current_metadata.copy()
        new_metadata["suspended"] = not is_suspended
        
        # Mettre à jour l'utilisateur via l'API Admin
        supabase.auth.admin.update_user_by_id(employee_id, {"user_metadata": new_metadata})
        
        action = "réactivé" if is_suspended else "suspendu"
        logger.info(f"L'employé {employee_id} a été {action} par l'admin {user.id}")
        
        return RedirectResponse(url="/dashboard/equipe?success=Statut mis à jour", status_code=303)
    except Exception as exc:
        logger.error(f"Erreur lors du changement de statut de l'employé : {exc}")
        return RedirectResponse(url="/dashboard/equipe?error=Impossible de modifier le statut", status_code=303)


@router.get("/dashboard/comptabilisation", response_class=HTMLResponse)
async def comptabilisation_page(request: Request, error: Optional[str] = None, success: Optional[str] = None):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    metadata = _metadata_from_user(user)
    if metadata.get("user_role") != "admin" and metadata.get("role_code") != "comptable":
        return RedirectResponse(url="/dashboard", status_code=303)
    
    company_id = metadata.get("company_id")
    
    documents = []
    try:
        # Récupération des documents de l'entreprise
        res = supabase.table("supporting_documents").select("*").eq("company_id", company_id).order("created_at", descending=True).execute()
        documents = res.data
        
        # Ajout des URLs publiques pour chaque document
        for doc in documents:
            doc["public_url"] = supabase.storage.from_(DOCUMENTS_BUCKET).get_public_url(doc["file_path"])
    except Exception as exc:
        logger.error(f"Erreur récupération documents : {exc}")

    return templates.TemplateResponse(
        "comptabilisation.html", 
        _template_context(request, user=user, metadata=metadata, documents=documents, error=error, success=success)
    )


@router.get("/dashboard/justificatifs", response_class=HTMLResponse)
async def justificatifs_page(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    metadata = _metadata_from_user(user)
    if metadata.get("user_role") != "admin" and metadata.get("role_code") != "gestionnaire_piece":
        return RedirectResponse(url="/dashboard", status_code=303)
    
    # Simulation de données pour le moment
    stats = {"unpaid": 12, "paid": 45, "in_progress": 8}
    return templates.TemplateResponse("justificatifs.html", _template_context(request, user=user, metadata=metadata, stats=stats))


@router.get("/dashboard/stock", response_class=HTMLResponse)
async def stock_page(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    metadata = _metadata_from_user(user)
    category = _get_activity_category(metadata.get("activity"))
    if category != "bien" or (metadata.get("user_role") != "admin" and metadata.get("role_code") != "gestionnaire_stock"):
        return RedirectResponse(url="/dashboard", status_code=303)
    
    # Simulation d'alertes et valeur
    alerts = [{"product": "Riz 50kg", "reason": "Stock bas (5 restants)"}, {"product": "Huile 1L", "reason": "Date expiration proche"}]
    stock_value = 15450000 # CFA
    return templates.TemplateResponse("stock.html", _template_context(request, user=user, metadata=metadata, alerts=alerts, stock_value=stock_value))


@router.get("/dashboard/audit", response_class=HTMLResponse)
async def audit_page(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    metadata = _metadata_from_user(user)
    if metadata.get("user_role") != "admin" and metadata.get("role_code") not in ["auditeur_interne", "auditeur_externe"]:
        return RedirectResponse(url="/dashboard", status_code=303)
    
    # Statut du rapport d'audit
    audit_status = "draft" # draft, internal_validated, external_validated, owner_validated, archived
    return templates.TemplateResponse("audit.html", _template_context(request, user=user, metadata=metadata, audit_status=audit_status))


@router.get("/dashboard/tresorerie", response_class=HTMLResponse)
async def tresorerie_page(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    metadata = _metadata_from_user(user)
    if metadata.get("user_role") != "admin" and metadata.get("role_code") not in ["comptable", "tresorier"]:
        return RedirectResponse(url="/dashboard", status_code=303)
    
    # Simulation de flux
    cash_flow = {"in": 2500000, "out": 1800000, "pending_owner": 2}
    return templates.TemplateResponse("tresorerie.html", _template_context(request, user=user, metadata=metadata, cash_flow=cash_flow))


@router.get("/dashboard/analyse", response_class=HTMLResponse)
async def analyse_page(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    metadata = _metadata_from_user(user)
    if metadata.get("user_role") != "admin":
        return RedirectResponse(url="/dashboard", status_code=303)
    
    return templates.TemplateResponse("analyse.html", _template_context(request, user=user, metadata=metadata))


@router.post("/dashboard/comptabilisation/upload")
async def upload_document(
    request: Request,
    document_type: str = Form(...),
    file: UploadFile = File(...),
):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    metadata = _metadata_from_user(user)
    company_id = metadata.get("company_id")
    
    try:
        # 1. Upload du fichier
        file_ext = Path(file.filename).suffix
        file_path = f"{company_id}/{uuid.uuid4()}{file_ext}"
        
        supabase.storage.from_(DOCUMENTS_BUCKET).upload(
            file_path,
            file.file.read(),
            {"content-type": file.content_type}
        )
        
        # 2. Enregistrement en base
        doc_data = {
            "company_id": company_id,
            "uploaded_by": user.id,
            "file_path": file_path,
            "file_name": file.filename,
            "document_type": document_type,
            "status": "uploaded"
        }
        supabase.table("supporting_documents").insert(doc_data).execute()
        
        return RedirectResponse(url="/dashboard/comptabilisation?success=Pièce importée avec succès", status_code=303)
    except Exception as exc:
        logger.error(f"Erreur upload document : {exc}")
        return RedirectResponse(url="/dashboard/comptabilisation?error=Erreur lors de l'importation", status_code=303)


@router.post("/dashboard/comptabilisation/auto-journalize")
async def auto_journalize(request: Request, doc_id: str = Form(...)):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    try:
        # 1. Récupérer le document
        res = supabase.table("supporting_documents").select("*").eq("id", doc_id).single().execute()
        doc = res.data
        if not doc:
            raise RuntimeError("Document introuvable")
        
        # 2. Utilisation du Cœur Cognitif (Agent IA)
        is_authentic, error_msg = ai_engine.verify_authenticity(doc["file_name"])
        
        if is_authentic:
            # Succès : Auto-journalisation avec SYSCOHADA via le service IA
            ai_results = ai_engine.auto_journalize(doc["document_type"], doc["file_name"])
            
            update_data = {
                "status": "journalized",
                "invoice_number": ai_results["invoice_number"],
                "has_qr_code": ai_results["has_qr_code"],
                "ai_metadata": ai_results
            }
            msg = "success=Journalisation effectuée par l'IA (Plan SYSCOHADA appliqué)"
        else:
            # Échec : Document invalide
            update_data = {
                "status": "invalid",
                "validation_error_message": error_msg
            }
            msg = f"error={error_msg}"
            logger.warning(f"NOTIFICATION: Document {doc_id} invalide pour l'entreprise {doc['company_id']}")

        supabase.table("supporting_documents").update(update_data).eq("id", doc_id).execute()
        return RedirectResponse(url=f"/dashboard/comptabilisation?{msg}", status_code=303)
        
    except Exception as exc:
        logger.error(f"Erreur auto-journalisation : {exc}")
        return RedirectResponse(url="/dashboard/comptabilisation?error=Erreur technique lors de l'analyse IA", status_code=303)


@router.post("/dashboard/comptabilisation/replace")
async def replace_document(
    request: Request,
    old_doc_id: str = Form(...),
    file: UploadFile = File(...),
):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    try:
        # 1. Récupérer l'ancien document
        res = supabase.table("supporting_documents").select("*").eq("id", old_doc_id).single().execute()
        old_doc = res.data
        
        # 2. Upload du nouveau fichier
        file_ext = Path(file.filename).suffix
        file_path = f"{old_doc['company_id']}/{uuid.uuid4()}{file_ext}"
        supabase.storage.from_(DOCUMENTS_BUCKET).upload(file_path, file.file.read())
        
        # 3. Nouvelle vérification via le Cœur Cognitif
        is_authentic, error_msg = ai_engine.verify_authenticity(file.filename)
        
        if is_authentic:
            ai_results = ai_engine.auto_journalize(old_doc["document_type"], file.filename)
            update_data = {
                "file_path": file_path,
                "file_name": file.filename,
                "status": "journalized",
                "invoice_number": ai_results["invoice_number"],
                "ai_metadata": ai_results,
                "validation_error_message": None
            }
            msg = "success=Pièce remplacée et journalisée avec succès"
        else:
            # Deuxième échec -> Demande d'autorisation
            update_data = {
                "file_path": file_path,
                "file_name": file.filename,
                "status": "authorization_requested",
                "validation_error_message": f"Deuxième échec : {error_msg}"
            }
            msg = "error=Nouvel échec. Le responsable doit maintenant autoriser manuellement cette pièce."
            logger.warning(f"NOTIFICATION OWNER: Autorisation requise pour la pièce {old_doc_id}")

        supabase.table("supporting_documents").update(update_data).eq("id", old_doc_id).execute()
        return RedirectResponse(url=f"/dashboard/comptabilisation?{msg}", status_code=303)
        
    except Exception as exc:
        logger.error(f"Erreur remplacement document : {exc}")
        return RedirectResponse(url="/dashboard/comptabilisation?error=Erreur lors du remplacement", status_code=303)


@router.get("/admin/kyb", response_class=HTMLResponse)
async def admin_kyb_page(request: Request, error: Optional[str] = None, success: Optional[str] = None):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    metadata = _metadata_from_user(user)
    # Pour le test Master, on autorise l'admin de l'entreprise à voir l'interface admin plateforme
    # Dans la réalité, ce serait restreint à un super_admin
    if metadata.get("user_role") != "admin":
        return RedirectResponse(url="/dashboard", status_code=303)
    
    pending_users = []
    try:
        # On récupère tous les utilisateurs en attente de vérification
        all_users_res = supabase.auth.admin.list_users()
        for u in all_users_res:
            meta = getattr(u, "user_metadata", {}) or {}
            if meta.get("account_status") == "pending_verification":
                # Génération des URLs pour les documents
                u.justificatif_url = supabase.storage.from_(AUTHORIZATION_BUCKET).get_public_url(meta.get("justificatif_file_path")) if meta.get("justificatif_file_path") else "#"
                u.authorization_url = supabase.storage.from_(AUTHORIZATION_BUCKET).get_public_url(meta.get("authorization_file_path")) if meta.get("authorization_file_path") else None
                pending_users.append(u)
    except Exception as exc:
        logger.error(f"Erreur admin list users : {exc}")
        error = f"Erreur technique : {exc}"

    return templates.TemplateResponse(
        "admin_kyb.html", 
        _template_context(request, user=user, metadata=metadata, users=pending_users, error=error, success=success)
    )


@router.post("/admin/kyb/approve")
async def admin_approve_user(request: Request, user_id: str = Form(...)):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    try:
        # Mise à jour du statut de l'utilisateur
        res = supabase.auth.admin.get_user_by_id(user_id)
        current_meta = getattr(res.user, "user_metadata", {}) or {}
        current_meta["account_status"] = "verified"
        
        supabase.auth.admin.update_user_by_id(user_id, {"user_metadata": current_meta})
        logger.info(f"ADMIN : Utilisateur {user_id} approuvé par {user.id}")
        
        return RedirectResponse(url="/admin/kyb?success=Entreprise approuvée avec succès", status_code=303)
    except Exception as exc:
        logger.error(f"Erreur approbation admin : {exc}")
        return RedirectResponse(url=f"/admin/kyb?error=Erreur : {exc}", status_code=303)


@router.post("/admin/kyb/reject")
async def admin_reject_user(request: Request, user_id: str = Form(...)):
    try:
        user = await _current_user(request)
    except HTTPException:
        return _auth_redirect()
    
    try:
        # On pourrait supprimer l'utilisateur ou simplement changer son statut
        current_meta = {"account_status": "rejected"}
        supabase.auth.admin.update_user_by_id(user_id, {"user_metadata": current_meta})
        
        return RedirectResponse(url="/admin/kyb?success=Inscription rejetée", status_code=303)
    except Exception as exc:
        logger.error(f"Erreur rejet admin : {exc}")
        return RedirectResponse(url=f"/admin/kyb?error=Erreur : {exc}", status_code=303)


@router.get("/auth/me")
async def me(request: Request):
    try:
        user = await _current_user(request)
    except HTTPException as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    return {"id": user.id, "email": getattr(user, "email", None), "metadata": _metadata_from_user(user)}


