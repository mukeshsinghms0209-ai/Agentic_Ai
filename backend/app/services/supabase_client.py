import os
from typing import Any, Dict, Optional
import httpx

from app.config import get_settings


class SupabaseService:
    """Lightweight Supabase connectivity & configuration service."""

    def __init__(self, url: Optional[str] = None, publishable_key: Optional[str] = None):
        settings = get_settings()
        self.url = (url if url is not None else settings.supabase_url or os.getenv("SUPABASE_URL", "")).strip().rstrip("/")
        self.publishable_key = (
            publishable_key
            if publishable_key is not None
            else settings.supabase_publishable_key or os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
        ).strip()

    def is_configured(self) -> bool:
        return bool(
            self.url
            and self.publishable_key
            and "your-project-ref" not in self.url
            and "your_supabase_publishable_key" not in self.publishable_key
        )

    def check_health(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"configured": False, "reachable": False, "url": None}
        try:
            res = httpx.get(
                f"{self.url}/auth/v1/settings",
                headers={"apikey": self.publishable_key},
                timeout=5.0,
            )
            return {
                "configured": True,
                "reachable": res.status_code == 200,
                "status_code": res.status_code,
                "url": self.url,
            }
        except Exception as exc:
            return {
                "configured": True,
                "reachable": False,
                "error": str(exc),
                "url": self.url,
            }
