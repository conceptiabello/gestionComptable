---
name: testing-gestion-comptable
description: Test the gestionComptable FastAPI application. Use when verifying template rendering, conditional UI logic, or auth-dependent features.
---

# Testing gestionComptable

## Architecture
- **Backend**: FastAPI (Python) with Supabase for auth and database
- **Frontend**: Jinja2 server-side templates with Bootstrap 5
- **Entry point**: `app/main.py` (FastAPI app)
- **Auth routes**: `app/auth/router.py`
- **Templates**: `app/templates/`
- **Main branch**: `master`

## Devin Secrets Needed
- `SUPABASE_URL` — Supabase project URL
- `SUPABASE_SERVICE_ROLE_KEY` — Supabase service role key

Without these, `app/core/supabase.py` raises `RuntimeError` on import, preventing the app from starting.

## Running the App Locally
```bash
cd /home/ubuntu/repos/gestionComptable
pip install fastapi jinja2 uvicorn python-multipart supabase python-dotenv
# Set env vars or create .env with SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Testing Without Supabase Credentials
When Supabase credentials are unavailable, you can still test Jinja2 template conditional rendering directly:

```python
from jinja2 import Environment, FileSystemLoader

def mock_url_for(name, **kwargs):
    if name == "static":
        return f"/static/{kwargs.get('path', '')}"
    return f"/{name}"

env = Environment(loader=FileSystemLoader("app/templates"))
template = env.get_template("dashboard.html")
html = template.render(
    url_for=mock_url_for,
    is_expert_comptable=True,  # or False
    is_accounting_firm=True,
    company_name="Test",
    activity_label="Expert Comptable",
)
# Then assert on presence/absence of specific href links in the rendered HTML
```

This approach is useful for testing any `{% if %}` conditional display logic in templates.

## User Metadata Structure
During signup, user metadata is stored in Supabase auth with these fields:
- `activity_bien` / `activity_service` / `activity` — the user's chosen activity
- `company_name`, `categories`, `enterprise_type_bien`, `enterprise_type_service`
- `first_name`, `last_name`, `phone`

The dashboard route in `app/main.py` reads these to determine conditional UI flags.

## Key Conditional UI Elements
- **"Entreprise" sidebar link**: Only shown when `is_expert_comptable=True`
- **"Modifier l'entreprise" quick-action**: Only shown when `is_expert_comptable=True`
- **"Gérer client" sidebar link**: Only shown when `is_accounting_firm=True`

## Tips
- The signup form is a multi-step wizard (5 steps) in `signup.html`
- Activities and enterprise types are loaded from Supabase database tables
- The `requirements.txt` only lists `pytest` — install other deps manually
- No CI is configured on this repo
