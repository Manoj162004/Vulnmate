"""
Security Crew Orchestrator
Coordinates all AI agents to perform comprehensive security assessments.
Uses CrewAI for multi-agent orchestration with the Coordinator agent managing all others.
"""
import asyncio
import logging
from typing import Any, Callable, Dict, List, Optional

from agents.base_agent import BaseSecurityAgent, AgentEvent
from agents.terminal_agent import TerminalAgent, TrafficAgent
from agents.scanner_agent import ScannerAgent, ExploitAgent

logger = logging.getLogger("vulnmate.agents.orchestrator")


class CoordinatorAgent(BaseSecurityAgent):
    """
    Security coordinator: the master agent that delegates to specialists.
    Decides what to test, when, and which specialist handles each task.
    """

    def __init__(self, crew: "SecurityCrew"):
        super().__init__(name="Coordinator", temperature=0.2)
        self.crew = crew

    @property
    def system_prompt(self) -> str:
        return """You are a senior security architect coordinating a team of specialized AI agents.

Your team:
- Terminal Agent: Command-line recon and tool execution
- Traffic Agent: HTTP traffic analysis and injection detection  
- Scanner Agent: Automated vulnerability scanning and reporting
- Exploit Agent: Payload crafting, PoC development, bug reports

Your responsibilities:
1. Analyze the target and define a testing strategy
2. Delegate tasks to the right specialist agents
3. Synthesize all findings into actionable intelligence
4. Prioritize the most critical attack paths
5. Ensure comprehensive coverage without missing attack surface
6. Adapt the strategy based on findings (pivot when needed)

Always think like an attacker. Follow OWASP Testing Guide methodology."""

    async def create_strategy(self, target: str, objective: str) -> dict:
        """Create a comprehensive testing strategy."""
        prompt = f"""Target: {target}
Objective: {objective}

Create a comprehensive penetration testing strategy.
Assign each task to the right agent and explain the rationale.

Return JSON:
{{
  "target": "{target}",
  "objective": "{objective}",
  "phases": [
    {{
      "phase": "Phase name",
      "agent": "Terminal Agent|Traffic Agent|Scanner Agent|Exploit Agent",
      "tasks": ["task 1", "task 2"],
      "priority": "high|medium|low",
      "depends_on": []
    }}
  ],
  "estimated_duration": "X hours",
  "risk_notes": "any special considerations"
}}"""
        result = await self.ask(prompt)
        return {"strategy": result, "target": target}


class SecurityCrew:
    """
    Multi-agent security crew.
    Manages all agents, routes tasks, and aggregates findings.
    """

    def __init__(self):
        self.terminal_agent = TerminalAgent()
        self.traffic_agent = TrafficAgent()
        self.scanner_agent = ScannerAgent()
        self.exploit_agent = ExploitAgent()
        self.coordinator = CoordinatorAgent(self)

        self._agents = [
            self.coordinator,
            self.terminal_agent,
            self.traffic_agent,
            self.scanner_agent,
            self.exploit_agent,
        ]

        self._event_callbacks: List[Callable[[AgentEvent], None]] = []
        self.findings: List[dict] = []
        self.active_tasks: List[str] = []

        # Wire events from all agents
        for agent in self._agents:
            agent.on_event(self._relay_event)

    # ── Public API ────────────────────────────────────────────────────────────

    async def analyze_target(self, target: str, objective: str = "Full penetration test") -> dict:
        """
        Full security analysis workflow.
        Coordinator plans, specialists execute, findings are aggregated.
        """
        logger.info(f"Starting analysis of {target}")
        all_results = {}

        # 1. Coordinator creates strategy
        strategy = await self.coordinator.create_strategy(target, objective)
        all_results["strategy"] = strategy

        # 2. Terminal recon
        recon = await self.terminal_agent.run_recon(target)
        all_results["recon"] = recon

        # 3. Scanner creates scan plan
        scan_plan = await self.scanner_agent.create_scan_plan(target)
        all_results["scan_plan"] = scan_plan

        # 4. Report
        report = await self.scanner_agent.generate_report(self.findings)
        all_results["report"] = report

        logger.info(f"Analysis of {target} completed")
        return all_results

    async def analyze_request(self, request: dict) -> dict:
        """Analyze a single HTTP request with Traffic Agent."""
        return await self.traffic_agent.analyze_request(request)

    async def analyze_response(self, request: dict, response: dict) -> dict:
        """Analyze request+response pair with Traffic Agent."""
        return await self.traffic_agent.analyze_response(response, request)

    async def run_agent_task(self, agent_name: str, task: str, context: Optional[Dict] = None) -> str:
        """Run a specific task on a named agent."""
        agent = self._get_agent(agent_name)
        if not agent:
            raise ValueError(f"Unknown agent: {agent_name}")
        return await agent.run(task, context)

    async def craft_payload(self, vuln_type: str, context: dict) -> dict:
        """Delegate payload crafting to Exploit Agent."""
        return await self.exploit_agent.craft_payload(vuln_type, context)

    async def generate_poc(self, vulnerability: dict) -> str:
        """Generate PoC for a vulnerability."""
        return await self.exploit_agent.generate_poc(vulnerability)

    async def write_bug_report(self, finding: dict) -> str:
        """Generate bug bounty report."""
        return await self.exploit_agent.write_bug_report(finding)

    def get_all_status(self) -> List[dict]:
        """Get status of all agents."""
        return [agent.get_info() for agent in self._agents]

    # ── Events ────────────────────────────────────────────────────────────────

    def on_event(self, callback: Callable[[AgentEvent], None]):
        self._event_callbacks.append(callback)

    def _relay_event(self, event: AgentEvent):
        # Store significant findings
        if event.event_type == "task_completed" and isinstance(event.data, dict):
            self.findings.append({"agent": event.agent_name, "finding": event.data})

        for cb in list(self._event_callbacks):
            try:
                cb(event)
            except Exception as e:
                logger.debug(f"Event relay error: {e}")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _get_agent(self, name: str) -> Optional[BaseSecurityAgent]:
        name_map = {
            "terminal": self.terminal_agent,
            "traffic": self.traffic_agent,
            "scanner": self.scanner_agent,
            "exploit": self.exploit_agent,
            "coordinator": self.coordinator,
        }
        return name_map.get(name.lower())


# Global crew instance
crew = SecurityCrew()
