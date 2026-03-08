"""Agents API Routes - interface to the SecurityCrew"""
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from agents.orchestrator import crew
from websocket.manager import manager
from agents.base_agent import AgentEvent

router = APIRouter()
logger = logging.getLogger("vulnmate.routes.agents")


# ── Wire agent events → WS broadcast ─────────────────────────────────────────

def _on_agent_event(event: AgentEvent):
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(
                manager.broadcast_agent_event(event.agent_name, event.event_type, event.data)
            )
    except Exception as e:
        logger.debug(f"Agent event WS error: {e}")

crew.on_event(_on_agent_event)


# ── Models ────────────────────────────────────────────────────────────────────

class AnalyzeTargetRequest(BaseModel):
    target: str
    objective: str = "Full penetration test"

class AgentTaskRequest(BaseModel):
    agent: str
    task: str
    context: Optional[Dict[str, Any]] = None

class AnalyzeTrafficRequest(BaseModel):
    request: Dict[str, Any]
    response: Optional[Dict[str, Any]] = None

class CraftPayloadRequest(BaseModel):
    vuln_type: str
    context: Dict[str, Any] = {}

class GeneratePocRequest(BaseModel):
    vulnerability: Dict[str, Any]

class BugReportRequest(BaseModel):
    finding: Dict[str, Any]


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/agents/status")
async def get_agents_status():
    """Get status of all AI agents."""
    return {"agents": crew.get_all_status()}


@router.post("/analyze")
async def analyze_target(req: AnalyzeTargetRequest, background_tasks: BackgroundTasks):
    """
    Start a full security analysis of a target (runs in background).
    Progress is streamed via WebSocket agent events.
    """
    async def _run():
        try:
            result = await crew.analyze_target(req.target, req.objective)
            await manager.broadcast({
                "type": "analysis_complete",
                "target": req.target,
                "result": result,
            })
        except Exception as e:
            await manager.broadcast({
                "type": "analysis_error",
                "target": req.target,
                "error": str(e),
            })

    background_tasks.add_task(_run)
    return {"status": "started", "target": req.target, "message": "Analysis running in background"}


@router.post("/task")
async def run_agent_task(req: AgentTaskRequest):
    """Run a specific task on a named agent."""
    try:
        result = await crew.run_agent_task(req.agent, req.task, req.context)
        return {"agent": req.agent, "result": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze-traffic")
async def analyze_traffic(req: AnalyzeTrafficRequest):
    """Analyze an HTTP request (and optionally response) with Traffic Agent."""
    try:
        req_analysis = await crew.analyze_request(req.request)
        resp_analysis = None
        if req.response:
            resp_analysis = await crew.analyze_response(req.request, req.response)
        return {
            "request_analysis": req_analysis,
            "response_analysis": resp_analysis,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/craft-payload")
async def craft_payload(req: CraftPayloadRequest):
    """Generate payloads for a specific vulnerability type."""
    try:
        return await crew.craft_payload(req.vuln_type, req.context)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-poc")
async def generate_poc(req: GeneratePocRequest):
    """Generate a Proof of Concept for a vulnerability."""
    try:
        poc = await crew.generate_poc(req.vulnerability)
        return {"poc": poc}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/bug-report")
async def write_bug_report(req: BugReportRequest):
    """Generate a professional bug bounty report."""
    try:
        report = await crew.write_bug_report(req.finding)
        return {"report": report}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/findings")
async def get_findings():
    """Get all findings collected by the crew."""
    return {"findings": crew.findings, "count": len(crew.findings)}
