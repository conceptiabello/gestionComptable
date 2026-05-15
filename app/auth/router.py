from fastapi import APIRouter, HTTPException
from app.auth.schemas import SignUpRequest, LoginRequest, ForgotPasswordRequest, ResetPasswordRequest, AuthResponse
from app.auth.service import signup_user, login_user, send_reset_password, update_password

router = APIRouter(prefix="/auth", tags=["Auth"])

@router.post("/signup", response_model=AuthResponse)
def signup(data: SignUpRequest):
    try:
        signup_user(
            data.email,
            data.password,
            data.first_name,
            data.last_name,
            data.phone,
            data.user_type
        )
        return {"message": "Inscription réussie. Vérifie ton email pour confirmer ton compte."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/login")
def login(data: LoginRequest):
    try:
        res = login_user(data.email, data.password)
        return res
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))

@router.post("/forgot-password", response_model=AuthResponse)
def forgot_password(data: ForgotPasswordRequest):
    try:
        send_reset_password(data.email)
        return {"message": "Email de réinitialisation envoyé."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/reset-password", response_model=AuthResponse)
def reset_password(data: ResetPasswordRequest):
    try:
        update_password(data.new_password)
        return {"message": "Mot de passe mis à jour avec succès."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/logout", response_model=AuthResponse)
def logout():
    return {"message": "Déconnexion réussie."}