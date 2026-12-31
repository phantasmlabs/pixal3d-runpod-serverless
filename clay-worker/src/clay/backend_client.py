"""Common HTTP transport for Clay compute requests."""

import httpx

from clay.config import Config


class BackendClient:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.backend_url = config.gpu_backend.url.rstrip("/")

    def _post(self, endpoint: str, payload: dict) -> dict:
        headers = {}
        if self.config.gpu_backend.api_key:
            headers["Authorization"] = f"Bearer {self.config.gpu_backend.api_key}"
        with httpx.Client(timeout=900) as client:
            resp = client.post(f"{self.backend_url}{endpoint}", json=payload, headers=headers)
            resp.raise_for_status()
            return resp.json()
