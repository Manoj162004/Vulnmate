"""Repeater API Routes"""
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Optional

from proxy.repeater import repeater

router = APIRouter()
logger = logging.getLogger("vulnmate.routes.repeater")


class SendRequest(BaseModel):
    method: str = "GET"
    url: str
    headers: Optional[Dict[str, str]] = None
    body: Optional[str] = None
    params: Optional[Dict[str, str]] = None


@router.post("/send")
async def send_request(req: SendRequest):
    """Send a custom HTTP request and return the response."""
    try:
        result = await repeater.send(
            method=req.method,
            url=req.url,
            headers=req.headers,
            body=req.body,
            params=req.params,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/history")
async def get_history(limit: int = 100):
    """Get repeater request/response history."""
    return {"history": repeater.get_history(limit=limit)}


@router.delete("/history")
async def clear_history():
    repeater.clear_history()
    return {"status": "cleared"}
