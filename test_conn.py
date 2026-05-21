import os
from dotenv import load_dotenv
from supabase import create_client
from pathlib import Path

load_dotenv(".env")

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_ANON_KEY")

print(f"Testing connection to: {url}")
try:
    supabase = create_client(url, key)
    # Simple call to see if it resolves
    res = supabase.table("supporting_documents").select("*", count="exact").limit(1).execute()
    print("Connection successful!")
except Exception as e:
    print(f"Connection failed: {e}")
