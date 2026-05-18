
from pathlib import Path
from dotenv import load_dotenv
import os
from supabase import create_client, Client

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_KEY")

if not supabase_url or not supabase_key:
    raise RuntimeError(f"Missing Supabase env vars: url={supabase_url}, key={supabase_key}")

supabase: Client = create_client(supabase_url, supabase_key)