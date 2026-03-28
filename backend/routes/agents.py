"""Agents API Routes — V4 Elite"""
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from agents.orchestrator import crew
from websocket.manager import manager
from agents.base_agent import AgentEvent

router = APIRouter()
logger = logging.getLogger("vulnmate.routes.agents")


# ── WebSocket bridge ──────────────────────────────────────────────────────────

def _on_agent_event(event: AgentEvent):
    try:
        manager.broadcast_threadsafe({
            "type": "agent_event",
            "agent": event.agent_name,
            "event": event.event_type,
            "data": event.data,
            "timestamp": event.timestamp,
        })
    except Exception as e:
        logger.debug(f"Agent event WS error: {e}")

crew.on_event(_on_agent_event)


# ── Request Models ────────────────────────────────────────────────────────────

class AnalyzeTargetRequest(BaseModel):
    target: str
    objective: str = "Full penetration test"

class MissionRequest(BaseModel):
    target: str
    objective: str = "Full autonomous penetration test"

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

class VerifyFindingRequest(BaseModel):
    finding: Dict[str, Any]


# ── Status & Info ─────────────────────────────────────────────────────────────

@router.get("/agents/status")
async def get_agents_status():
    """Get status of all 8 AI agents."""
    return {"agents": crew.get_all_status()}


@router.get("/mission/status")
async def get_mission_status():
    """Get current mission phase, finding count, elapsed time."""
    return crew.get_mission_summary()


@router.get("/attack-chains")
async def get_attack_chains():
    """Get correlated multi-step exploit chains from current mission."""
    return {
        "attack_chains": crew.get_attack_chains(),
        "count": len(crew.get_attack_chains()),
    }


@router.get("/findings")
async def get_findings():
    """Get all findings collected by the crew."""
    return {"findings": crew.findings, "count": len(crew.findings)}


@router.get("/tools/status")
async def get_tools_status():
    """List all pentest tools and their installation status."""
    from tools import list_available_tools
    import json
    return json.loads(list_available_tools())


# ── Mission Endpoints ─────────────────────────────────────────────────────────

@router.post("/mission")
async def launch_mission(req: MissionRequest, background_tasks: BackgroundTasks):
    """
    Launch a full autonomous OODA pentesting mission.
    Runs in background; progress streamed via WebSocket.
    """
    async def _run():
        try:
            result = await crew.analyze_target(req.target, req.objective)
            await manager.broadcast({
                "type": "mission_complete",
                "target": req.target,
                "findings_count": len(crew.findings),
                "result_summary": str(result)[:500],
            })
        except Exception as e:
            logger.error(f"Mission error: {e}")
            await manager.broadcast({
                "type": "mission_error",
                "target": req.target,
                "error": str(e),
            })

    background_tasks.add_task(_run)
    return {
        "status": "launched",
        "target": req.target,
        "objective": req.objective,
        "message": "Autonomous OODA mission running. Monitor via WebSocket for live events.",
        "agents": ["Coordinator", "Recon", "Terminal", "Traffic", "Scanner", "Fuzzer", "Exploit", "Verifier"],
    }


@router.post("/analyze")
async def analyze_target(req: AnalyzeTargetRequest, background_tasks: BackgroundTasks):
    """Start a full security analysis (alias for /mission)."""
    return await launch_mission(MissionRequest(target=req.target, objective=req.objective), background_tasks)


@router.get("/mission/report")
async def get_mission_report():
    """Get the path to the current mission's markdown report."""
    try:
        from tools.mission_logger import get_active_mission
        ml = get_active_mission()
        if not ml:
            raise HTTPException(status_code=404, detail="No active mission with logger running")
        return ml.get_paths()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Agent Tasks ───────────────────────────────────────────────────────────────

@router.post("/task")
async def run_agent_task(req: AgentTaskRequest):
    """Run a specific task on a named agent (recon/terminal/traffic/scanner/exploit/fuzzer/verifier/coordinator)."""
    try:
        result = await crew.run_agent_task(req.agent, req.task, req.context)
        return {"agent": req.agent, "result": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/verify")
async def verify_finding(req: VerifyFindingRequest):
    """Run Verifier Agent on a suspected finding — requires 2+ independent confirmations."""
    try:
        result = await crew.verify_finding(req.finding)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Traffic Analysis ──────────────────────────────────────────────────────────

@router.post("/analyze-traffic")
async def analyze_traffic(req: AnalyzeTrafficRequest):
    """Analyze HTTP request (and optionally response) with Traffic Agent."""
    try:
        req_analysis = await crew.analyze_request(req.request)
        resp_analysis = None
        if req.response:
            resp_analysis = await crew.analyze_response(req.request, req.response)
        return {"request_analysis": req_analysis, "response_analysis": resp_analysis}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Exploit Tools ─────────────────────────────────────────────────────────────

@router.post("/craft-payload")
async def craft_payload(req: CraftPayloadRequest):
    """Generate dynamic context-aware payloads for a vulnerability type."""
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
