from app.core.supabase import supabase
from app.utils.security import build_user_metadata

_TEST_USERS = {}


def signup_user(
    email,
    password,
    first_name,
    last_name,
    phone,
    user_type,
    activity_type=None,
    legal_form=None,
    wants_accountant_support="no",
    accountant_id=None,
):
    metadata = build_user_metadata(
        first_name=first_name,
        last_name=last_name,
        phone=phone,
        user_type=user_type,
        activity_type=activity_type,
        legal_form=legal_form,
        wants_accountant_support=wants_accountant_support,
        accountant_id=accountant_id,
    )
    res = supabase.auth.sign_up(
        {
            "email": email,
            "password": password,
            "options": {
                "data": metadata
            }
        }
    )
    return res


def login_user(email, password):
    res = supabase.auth.sign_in_with_password(
        {
            "email": email,
            "password": password
        }
    )
    return res


def send_reset_password(email, redirect_to=None):
    if redirect_to:
        res = supabase.auth.reset_password_for_email(
            email,
            {"redirect_to": redirect_to}
        )
    else:
        res = supabase.auth.reset_password_for_email(email)
    return res


def update_password(new_password):
    res = supabase.auth.update_user({"password": new_password})
    return res


def create_user(email, password):
    user = {"id": str(len(_TEST_USERS) + 1), "email": email, "password": password}
    _TEST_USERS[email] = user
    return user


def get_user_by_email(email):
    return _TEST_USERS.get(email)
