from fastapi import FastAPI, Form, File, UploadFile, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from supabase import create_client, Client
from dotenv import load_dotenv
import os
import uuid
import json

load_dotenv()

app = FastAPI()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("SUPABASE_URL or SUPABASE_KEY is missing")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)


@app.post("/register")
async def register(
    email: str = Form(...),
    password: str = Form(...),

    full_name: str = Form(...),
    phone: str = Form(None),
    country: str = Form(None),

    business_name: str = Form(...),
    activity_codes: str = Form(...),  # JSON string: ["A01","B02"]
    wants_accountant: str = Form("no"),  # yes/no
    accountant_id: str = Form(None),

    role_title: str = Form(None),
    order_number: str = Form(None),

    category_code: str = Form(None),
    type_code: str = Form(None),
    legal_form_code: str = Form(None),

    ifi: str = Form(None),
    rccm: str = Form(None),

    authorization_file: UploadFile | None = File(None),
):
    try:
        auth_res = supabase.auth.sign_up(
            {
                "email": email,
                "password": password,
                "options": {
                    "data": {
                        "full_name": full_name,
                    }
                },
            }
        )

        user = auth_res.user
        if not user:
            raise HTTPException(status_code=400, detail="User creation failed")

        supabase.table("profiles").insert(
            {
                "id": user.id,
                "email": email,
                "full_name": full_name,
                "phone": phone,
                "country": country,
                "role_title": role_title,
                "order_number": order_number,
            }
        ).execute()

        try:
            activity_list = json.loads(activity_codes)
            if not isinstance(activity_list, list) or len(activity_list) == 0:
                raise ValueError
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid activity_codes format")

        authorization_url = None
        if authorization_file:
            filename = f"{user.id}/{uuid.uuid4()}_{authorization_file.filename}"
            supabase.storage.from_("authorizations").upload(
                filename,
                authorization_file.file.read(),
                {"content-type": authorization_file.content_type or "application/octet-stream"},
            )
            authorization_url = supabase.storage.from_("authorizations").get_public_url(filename)

        enterprise_res = supabase.table("enterprises").insert(
            {
                "owner_id": user.id,
                "business_name": business_name,
                "wants_accountant": wants_accountant == "yes",
                "accountant_id": accountant_id if wants_accountant == "yes" else None,
                "category_code": category_code,
                "type_code": type_code,
                "legal_form_code": legal_form_code,
                "ifi": ifi,
                "rccm": rccm,
                "authorization_file_url": authorization_url,
            }
        ).execute()

        enterprise = enterprise_res.data[0] if enterprise_res.data else None
        if not enterprise:
            raise HTTPException(status_code=400, detail="Enterprise creation failed")

        for code in activity_list:
            supabase.table("enterprise_activities").insert(
                {
                    "enterprise_id": enterprise["id"],
                    "activity_code": code,
                }
            ).execute()

        return RedirectResponse(url="/login?signup=success", status_code=303)

    except Exception as e:
        return JSONResponse(status_code=400, content={"error": str(e)})