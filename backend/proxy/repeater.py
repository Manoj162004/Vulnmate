"""
HTTP Repeater
Sends/replays HTTP requests with custom headers and body.
Stores full request-response history.
"""
import time
import uuid
import logging
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("vulnmate.proxy.repeater")


class RepeaterEntry:
    """One repeater history entry (request + response pair)."""

    def __init__(self, request: dict, response: dict):
        self.id = str(uuid.uuid4())
        self.timestamp = time.time()
        self.request = request
        self.response = response

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "request": self.request,
            "response": self.response,
        }


class Repeater:
    """
    Sends arbitrary HTTP requests and stores response history.
    SSL verification is intentionally disabled for pen-testing use.
    """

    MAX_HISTORY = 500

    def __init__(self):
        self.history: List[RepeaterEntry] = []
        self._client = httpx.AsyncClient(
            verify=False,      # Ignore SSL cert errors
            follow_redirects=True,
            timeout=30.0,
        )

    async def send(
        self,
        method: str,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        body: Optional[str] = None,
        params: Optional[Dict[str, str]] = None,
    ) -> dict:
        """
        Send an HTTP request and return a response dict.
        Automatically records in history.
        """
        method = method.upper()
        headers = headers or {}
        start = time.perf_counter()

        req_snapshot = {
            "method": method,
            "url": url,
            "headers": headers,
            "body": body or "",
            "params": params or {},
        }

        try:
            resp = await self._client.request(
                method=method,
                url=url,
                headers=headers,
                content=body.encode() if body else None,
                params=params,
            )
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

            resp_snapshot = {
                "status_code": resp.status_code,
                "headers": dict(resp.headers),
                "body": resp.text,
                "time_ms": elapsed_ms,
                "size_bytes": len(resp.content),
            }

            entry = RepeaterEntry(req_snapshot, resp_snapshot)
            self._record(entry)

            logger.info(f"[REPEATER] {method} {url} → {resp.status_code} ({elapsed_ms}ms)")
            return entry.to_dict()

        except httpx.RequestError as e:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            error_resp = {
                "status_code": 0,
                "headers": {},
                "body": f"Request error: {e}",
                "time_ms": elapsed_ms,
                "size_bytes": 0,
            }
            entry = RepeaterEntry(req_snapshot, error_resp)
            self._record(entry)
            raise

    def get_history(self, limit: int = 100) -> List[dict]:
        return [e.to_dict() for e in self.history[-limit:]]

    def clear_history(self):
        self.history.clear()

    def _record(self, entry: RepeaterEntry):
        self.history.append(entry)
        if len(self.history) > self.MAX_HISTORY:
            self.history.pop(0)

    async def close(self):
        await self._client.aclose()


# Singleton
repeater = Repeater()
