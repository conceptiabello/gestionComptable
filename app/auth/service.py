from app.core.supabase import supabase
from app.utils.security import build_user_metadata

def signup_user(email, password, first_name, last_name, phone, user_type):
    metadata = build_user_metadata(first_name, last_name, phone, user_type)
    res = supabase.auth.sign_up({
        "email": email,
        "password": password,
        "options": {
            "data": metadata
        }
    })
    return res

def login_user(email, password):
    res = supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })
    return res

def send_reset_password(email, redirect_to=None):
    payload = {"email": email}
    if redirect_to:
        payload["options"] = {"redirect_to": redirect_to}
    res = supabase.auth.reset_password_for_email(**payload)
    return res

def update_password(new_password):
    res = supabase.auth.update_user({"password": new_password})
    return res