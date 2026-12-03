"""HTTP client for the independently deployed AI inference service."""
from __future__ import annotations

import json
from typing import Protocol

import httpx

from app.core.config import settings


class AIServiceError(RuntimeError):
    pass


class AIClient(Protocol):
    def detect_image(self, data: bytes, filename: str, annotate: bool = True) -> dict: ...
    def detect_video(self, data: bytes, filename: str, gps_track: list[dict] | None = None) -> dict: ...
    def model_info(self) -> dict: ...


class HttpAIClient:
    def __init__(self, base_url: str, timeout: float, api_key: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.headers = {"X-API-Key": api_key} if api_key else {}

    def _post(self, path: str, files: dict, data: dict | None = None, params: dict | None = None) -> dict:
        try:
            r = httpx.post(f"{self.base_url}{path}", files=files, data=data, params=params, headers=self.headers,
                           timeout=self.timeout)
        except httpx.HTTPError as exc:
            raise AIServiceError(f"AI service unreachable: {exc}") from exc
        if r.status_code >= 400:
            raise AIServiceError(f"AI service error {r.status_code}: {r.text[:300]}")
        return r.json()

    def detect_image(self, data: bytes, filename: str, annotate: bool = True) -> dict:
        return self._post("/v1/detect", files={"file": (filename, data)}, params={"annotate": str(annotate).lower()})

    def detect_video(self, data: bytes, filename: str, gps_track: list[dict] | None = None) -> dict:
        form = {"gps_track": json.dumps(gps_track)} if gps_track else None
        return self._post("/v1/detect/video", files={"file": (filename, data)}, data=form)

    def model_info(self) -> dict:
        try:
            r = httpx.get(f"{self.base_url}/v1/model", headers=self.headers, timeout=5)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError as exc:
            raise AIServiceError(f"AI service unreachable: {exc}") from exc


_client: AIClient | None = None


def get_ai_client() -> AIClient:
    global _client
    if _client is None:
        _client = HttpAIClient(settings.ai_service_url, settings.ai_service_timeout_s, settings.ai_service_api_key)
    return _client


def set_ai_client(client: AIClient | None) -> None:
    """For tests / alternative transports."""
    global _client
    _client = client
