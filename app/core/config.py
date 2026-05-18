from pydantic import BaseModel
from dotenv import load_dotenv
import os

load_dotenv()

class Settings(BaseModel):
    supabase_url: str = os.getenv("SUPABASE_URL", "https://dhtcquhrwxpvrknklcac.supabase.co/rest/v1/")
    supabase_key: str = os.getenv("SUPABASE_KEY", "sb_publishable_H0YIKp2OHpqiDYDQy7LgNQ_Jhq77nn1")
    app_name: str = os.getenv("APP_NAME", "Fintech")

settings = Settings()