"""Proxy API Routes (start/stop proxy, interceptor control)"""
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, Optional

from proxy.proxy_server import proxy_server
from proxy.interceptor import interceptor
from websocket.manager import manager

router = APIRouter()
logger = logging.getLogger("vulnmate.routes.proxy")


# ── Pydantic Models ───────────────────────────────────────────────────────────

class StartProxyRequest(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8080

class ForwardRequest(BaseModel):
    request_id: str
    modified: Optional[Dict[str, Any]] = None

class DropRequest(BaseModel):
    request_id: str


# ── Intercept callback → WS broadcast ────────────────────────────────────────

def _on_intercept_event(event: str, data: dict):
    try:
        manager.broadcast_threadsafe({"type": event, "request": data})
    except Exception as e:
        logger.debug(f"WS broadcast error: {e}")

interceptor.on_event(_on_intercept_event)


# ── Also hook proxy addon → broadcast all traffic ────────────────────────────

def _on_proxy_request(req_data: dict):
    try:
        manager.broadcast_threadsafe({"type": "proxy_request", "request": req_data})
        # If interceptor is enabled, add to queue
        interceptor.intercept(
            method=req_data["method"],
            url=req_data["url"],
            headers=req_data["headers"],
            body=req_data.get("body", ""),
        )
    except Exception as e:
        logger.debug(f"Proxy request hook error: {e}")

proxy_server.addon.on_request(_on_proxy_request)


def _on_proxy_response(resp_data: dict):
    try:
        manager.broadcast_threadsafe({"type": "proxy_response", "response": resp_data})
    except Exception as e:
        logger.debug(f"Proxy response hook error: {e}")

proxy_server.addon.on_response(_on_proxy_response)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/start")
async def start_proxy(req: StartProxyRequest):
    """Start the MITM proxy."""
    result = await proxy_server.start(host=req.host, port=req.port)
    return result

@router.post("/stop")
async def stop_proxy():
    """Stop the MITM proxy."""
    result = await proxy_server.stop()
    return result

@router.get("/status")
async def proxy_status():
    """Get proxy running status."""
    return proxy_server.get_status()

# ── Interceptor Endpoints ─────────────────────────────────────────────────────

@router.post("/interceptor/enable")
async def enable_interceptor():
    interceptor.enable()
    return {"enabled": True}

@router.post("/interceptor/disable")
async def disable_interceptor():
    interceptor.disable()
    return {"enabled": False}

@router.post("/interceptor/toggle")
async def toggle_interceptor(body: dict):
    enabled = body.get("enabled", not interceptor.enabled)
    if enabled:
        interceptor.enable()
    else:
        interceptor.disable()
    return {"enabled": interceptor.enabled}

@router.get("/interceptor/queue")
async def get_queue():
    return {"requests": interceptor.get_queue(), "count": len(interceptor.queue)}

@router.post("/interceptor/forward")
async def forward_request(req: ForwardRequest):
    result = interceptor.forward(req.request_id, req.modified)
    if not result:
        raise HTTPException(status_code=404, detail="Request not found in queue")
    return result

@router.post("/interceptor/drop")
async def drop_request(req: DropRequest):
    result = interceptor.drop(req.request_id)
    if not result:
        raise HTTPException(status_code=404, detail="Request not found in queue")
    return result

@router.delete("/interceptor/queue")
async def clear_queue():
    interceptor.clear_queue()
    return {"status": "cleared"}
