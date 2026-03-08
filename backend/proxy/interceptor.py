"""
Request Interceptor
Pauses in-flight HTTP requests and places them into a queue
for the user (or AI agent) to inspect, modify, forward, or drop.
"""
import uuid
import logging
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("vulnmate.proxy.interceptor")


class InterceptedRequest:
    """Represents a held HTTP request awaiting user action."""

    def __init__(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        body: str = "",
    ):
        self.id: str = str(uuid.uuid4())
        self.timestamp: str = datetime.utcnow().isoformat()
        self.method: str = method.upper()
        self.url: str = url
        self.headers: Dict[str, str] = headers
        self.body: str = body
        self.modified: bool = False
        self.status: str = "pending"  # pending | forwarded | dropped | modified

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "method": self.method,
            "url": self.url,
            "headers": self.headers,
            "body": self.body,
            "modified": self.modified,
            "status": self.status,
        }


class Interceptor:
    """
    Intercept engine.
    When enabled, requests are held in self.queue rather than forwarded.
    Consumers (API routes / WebSocket) call forward() or drop() on each.
    """

    def __init__(self):
        self.enabled: bool = False
        self.queue: List[InterceptedRequest] = []
        self._callbacks: List[Callable[[str, dict], None]] = []

    # ── Toggle ──────────────────────────────────────────────────────────────

    def enable(self):
        self.enabled = True
        logger.info("Interceptor enabled")

    def disable(self):
        self.enabled = False
        logger.info("Interceptor disabled")

    # ── Intercept ────────────────────────────────────────────────────────────

    def intercept(
        self,
        method: str,
        url: str,
        headers: Dict[str, str],
        body: str = "",
    ) -> Optional[InterceptedRequest]:
        """
        Called by the proxy addon.
        Returns InterceptedRequest (paused) if interceptor enabled, else None.
        """
        if not self.enabled:
            return None

        req = InterceptedRequest(method, url, headers, body)
        self.queue.append(req)
        self._notify("new_request", req.to_dict())
        logger.debug(f"Intercepted {method} {url}")
        return req

    # ── Actions ──────────────────────────────────────────────────────────────

    def forward(
        self,
        request_id: str,
        modified_data: Optional[Dict[str, Any]] = None,
    ) -> Optional[dict]:
        """Forward a queued request (optionally with modifications)."""
        req = self._find(request_id)
        if not req:
            return None

        if modified_data:
            req.method = modified_data.get("method", req.method)
            req.url = modified_data.get("url", req.url)
            req.headers = modified_data.get("headers", req.headers)
            req.body = modified_data.get("body", req.body)
            req.modified = True

        req.status = "forwarded"
        self.queue.remove(req)
        self._notify("request_forwarded", req.to_dict())
        return req.to_dict()

    def drop(self, request_id: str) -> Optional[dict]:
        """Drop a queued request (it won't be sent)."""
        req = self._find(request_id)
        if not req:
            return None
        req.status = "dropped"
        self.queue.remove(req)
        self._notify("request_dropped", req.to_dict())
        return req.to_dict()

    # ── Queue helpers ────────────────────────────────────────────────────────

    def get_queue(self) -> List[dict]:
        return [r.to_dict() for r in self.queue]

    def clear_queue(self):
        self.queue.clear()

    # ── Callbacks ────────────────────────────────────────────────────────────

    def on_event(self, callback: Callable[[str, dict], None]):
        """Register listener: callback(event_name, request_dict)."""
        self._callbacks.append(callback)

    def _notify(self, event: str, data: dict):
        for cb in list(self._callbacks):
            try:
                cb(event, data)
            except Exception as e:
                logger.debug(f"Interceptor callback error: {e}")

    def _find(self, request_id: str) -> Optional[InterceptedRequest]:
        for req in self.queue:
            if req.id == request_id:
                return req
        return None


# Singleton interceptor
interceptor = Interceptor()
