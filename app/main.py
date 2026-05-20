from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.auth.router import router as auth_router

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title="Fintech UEMOA")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
_template_response = templates.TemplateResponse


def _template_response_compat(name: str, context: dict, status_code: int = 200, **kwargs):
    request = context.get("request")
    return _template_response(request, name, context, status_code=status_code, **kwargs)


templates.TemplateResponse = _template_response_compat

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.include_router(auth_router)


@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/register")
async def register_alias():
    return RedirectResponse(url="/signup", status_code=303)
