import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


class LazySupabaseClient:
    def __init__(self) -> None:
        self._client: Any | None = None

    def _build(self) -> Any:
        from supabase import create_client
        from supabase.client import ClientOptions

        supabase_url = os.getenv("SUPABASE_URL")
        service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        anon_key = os.getenv("SUPABASE_ANON_KEY")
        supabase_key = service_role_key or anon_key

        if not supabase_url or not supabase_key:
            raise RuntimeError("SUPABASE_URL et une cle SUPABASE_SERVICE_ROLE_KEY ou SUPABASE_ANON_KEY sont requis")

        return create_client(
            supabase_url,
            supabase_key,
            options=ClientOptions(postgrest_client_timeout=60, storage_client_timeout=60),
        )

    @property
    def client(self) -> Any:
        if self._client is None:
            self._client = self._build()
        return self._client

    def __getattr__(self, name: str) -> Any:
        return getattr(self.client, name)


supabase = LazySupabaseClient()
