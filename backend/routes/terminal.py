"""Terminal API Routes"""
import asyncio
import logging

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from typing import Optional

from terminal.session import session_manager
from terminal.sandbox import CommandSandbox, SecurityException
from websocket.manager import manager

router = APIRouter()
logger = logging.getLogger("vulnmate.routes.terminal")
sandbox = CommandSandbox(safe_mode=False)


# ── Pydantic Models ───────────────────────────────────────────────────────────

class CreateSessionResponse(BaseModel):
    session_id: str

class ExecuteRequest(BaseModel):
    command: str
    session_id: Optional[str] = None
    safe_mode: bool = False
    timeout: float = Field(default=30.0, ge=1.0, le=300.0)

class ExecuteResponse(BaseModel):
    session_id: str
    command: str
    output: str
    success: bool


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/session", response_model=CreateSessionResponse)
async def create_session():
    """Create a new terminal session."""
    session = session_manager.create()
    await session.start()
    return {"session_id": session.session_id}


@router.get("/sessions")
async def list_sessions():
    """List all active terminal sessions."""
    return {"sessions": session_manager.list_sessions()}


@router.delete("/session/{session_id}")
async def destroy_session(session_id: str):
    """Terminate a terminal session."""
    await session_manager.destroy(session_id)
    return {"status": "terminated", "session_id": session_id}


@router.post("/execute", response_model=ExecuteResponse)
async def execute_command(req: ExecuteRequest):
    """Execute a command in a terminal session."""
    # Validate command
    try:
        sandbox.validate(req.command, override_safe_mode=req.safe_mode)
    except SecurityException as e:
        raise HTTPException(status_code=403, detail=str(e))

    # Get or create session
    if req.session_id:
        session = session_manager.get(req.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
    else:
        session = session_manager.create()
        await session.start()

    # Execute
    try:
        output = await session.execute(req.command, timeout=req.timeout)
        return ExecuteResponse(
            session_id=session.session_id,
            command=req.command,
            output=output,
            success=True,
        )
    except Exception as e:
        logger.error(f"Command execution error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history/{session_id}")
async def get_terminal_history(session_id: str):
    """Get buffered output for a session."""
    session = session_manager.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session_id": session_id, "lines": session.output_buffer}


# ── Interactive WebSocket Terminal ────────────────────────────────────────────

@router.websocket("/ws/{session_id}")
async def terminal_websocket(websocket: WebSocket, session_id: str):
    """Real-time interactive terminal over WebSocket."""
    await websocket.accept()

    session = session_manager.get(session_id)
    if not session:
        session = session_manager.create()
        await session.start()

    # Register output callback → push to WS
    async def push_output(line: str):
        try:
            await websocket.send_json({"type": "terminal_output", "line": line})
        except Exception:
            pass

    # Wrap async callback in sync wrapper for the threading context
    loop = asyncio.get_event_loop()

    def sync_push(line: str):
        asyncio.run_coroutine_threadsafe(push_output(line), loop)

    session.on_output(sync_push)

    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "input":
                session.write_raw(data.get("data", ""))
            elif data.get("type") == "execute":
                cmd = data.get("command", "")
                try:
                    sandbox.validate(cmd, override_safe_mode=False)
                    session.write_raw(cmd + "\n")
                except SecurityException as e:
                    await websocket.send_json({"type": "error", "detail": str(e)})
    except WebSocketDisconnect:
        session.remove_output_callback(sync_push)
    except Exception as e:
        logger.error(f"Terminal WS error: {e}")
    finally:
        session.remove_output_callback(sync_push)
