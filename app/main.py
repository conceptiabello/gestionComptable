from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from app.auth.router import router as auth_router
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI()
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(auth_router)

@app.get("/")
async def home(request: Request):
    return templates.TemplateResponse(request, "index.html", {})