"""
MITM Proxy Engine
Provides an HTTP/HTTPS proxy server using mitmproxy.
"""
import asyncio
import logging
import threading
from typing import Optional, Callable

logger = logging.getLogger("vulnmate.proxy.server")


# ── mitmproxy addon to capture / hold requests ───────────────────────────────
try:
    import mitmproxy.http
    from mitmproxy import options
    from mitmproxy.tools.dump import DumpMaster
    MITMPROXY_AVAILABLE = True
except ImportError:
    MITMPROXY_AVAILABLE = False
    logger.warning("mitmproxy not installed. Proxy features will be limited.")


class VulnMateAddon:
    """
    mitmproxy addon that hooks into request/response flow and
    notifies registered callbacks (e.g. the WebSocket broadcaster).
    """

    def __init__(self):
        self._request_callbacks: list[Callable] = []
        self._response_callbacks: list[Callable] = []

    def on_request(self, cb: Callable):
        self._request_callbacks.append(cb)

    def on_response(self, cb: Callable):
        self._response_callbacks.append(cb)

    def request(self, flow: "mitmproxy.http.HTTPFlow"):
        req = flow.request
        data = {
            "id": id(flow),
            "method": req.method,
            "url": req.pretty_url,
            "headers": dict(req.headers),
            "body": req.content.decode("utf-8", errors="replace") if req.content else "",
        }
        for cb in self._request_callbacks:
            try:
                cb(data)
            except Exception as e:
                logger.debug(f"Request callback error: {e}")

    def response(self, flow: "mitmproxy.http.HTTPFlow"):
        resp = flow.response
        data = {
            "id": id(flow),
            "status_code": resp.status_code,
            "headers": dict(resp.headers),
            "body": resp.content.decode("utf-8", errors="replace") if resp.content else "",
        }
        for cb in self._response_callbacks:
            try:
                cb(data)
            except Exception as e:
                logger.debug(f"Response callback error: {e}")


class MITMProxy:
    """
    Manages the mitmproxy DumpMaster lifecycle.
    Runs in a dedicated background thread.
    """

    def __init__(self):
        self.running: bool = False
        self.port: int = 8080
        self._master: Optional["DumpMaster"] = None
        self._thread: Optional[threading.Thread] = None
        self.addon = VulnMateAddon()

    async def start(self, host: str = "127.0.0.1", port: int = 8080) -> dict:
        if self.running:
            return {"status": "already_running", "port": self.port}

        if not MITMPROXY_AVAILABLE:
            return {"status": "error", "detail": "mitmproxy not installed"}

        self.port = port
        loop = asyncio.get_event_loop()

        def _run():
            import asyncio as aio
            aio.set_event_loop(aio.new_event_loop())
            new_loop = aio.get_event_loop()

            opts = options.Options(listen_host=host, listen_port=port)
            self._master = DumpMaster(opts, with_termlog=False, with_dumper=False)
            self._master.addons.add(self.addon)

            try:
                new_loop.run_until_complete(self._master.run())
            except Exception as e:
                logger.info(f"Proxy loop ended: {e}")

        self._thread = threading.Thread(target=_run, daemon=True, name="proxy-thread")
        self._thread.start()
        self.running = True

        logger.info(f"MITM Proxy started on {host}:{port}")
        return {"status": "started", "host": host, "port": port}

    async def stop(self) -> dict:
        if not self.running:
            return {"status": "not_running"}

        if self._master:
            self._master.shutdown()

        self.running = False
        logger.info("MITM Proxy stopped")
        return {"status": "stopped"}

    def get_status(self) -> dict:
        return {
            "running": self.running,
            "port": self.port if self.running else None,
        }


# Singleton proxy instance
proxy_server = MITMProxy()
