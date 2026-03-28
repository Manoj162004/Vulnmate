"""
Security Crew Orchestrator — V4 OODA Elite
============================================
Full OODA Loop (Observe → Orient → Decide → Act) with:
- MissionMemory: shared state across ALL agents
- 7-agent crew: Coordinator, Recon, Terminal, Traffic, Scanner, Exploit, Fuzzer, Verifier
- Parallel agent dispatch where independent
- AttackChainBuilder: correlates findings into multi-step exploits
- DebriefEngine: lessons learned per phase feed next phase context
- MissionLogger: structured logs + markdown reports for every mission
"""
import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from agents.base_agent import BaseSecurityAgent, AgentEvent
from agents.terminal_agent import TerminalAgent, TrafficAgent
from agents.scanner_agent import ScannerAgent, ExploitAgent
from agents.recon_agent import ReconAgent
from agents.fuzzer_agent import FuzzerAgent
from agents.verifier_agent import VerifierAgent

logger = logging.getLogger("vulnmate.agents.orchestrator")


# ── Mission Memory ─────────────────────────────────────────────────────────────

class MissionMemory:
    """
    Shared state across all agents in a mission.
    Prevents duplication, informs every agent's next decision.
    """
    def __init__(self, target: str, objective: str):
        self.target = target
        self.objective = objective
        self.tech_profile: Optional[dict] = None
        self.attack_surface: Optional[dict] = None
        self.findings: List[dict] = []
        self.failed_paths: List[str] = []
        self.tested_vectors: List[str] = []
        self.strategy_history: List[str] = []
        self.phase: str = "init"
        self.lessons_learned: List[str] = []
        self.attack_chains: List[dict] = []
        self.start_time = datetime.utcnow()

    def to_context_dict(self) -> dict:
        return {
            "target": self.target,
            "objective": self.objective,
            "tech_profile": self.tech_profile,
            "attack_surface": self.attack_surface,
            "findings_count": len(self.findings),
            "finding_summaries": [
                f"{f.get('severity','?').upper()}: {f.get('title','?')}"
                for f in self.findings[-10:]
            ],
            "failed_paths": self.failed_paths[-20:],
            "lessons_learned": self.lessons_learned[-10:],
            "current_phase": self.phase,
        }


# ── Attack Chain Builder ───────────────────────────────────────────────────────

class AttackChainBuilder:
    """
    Correlates individual findings into multi-step exploit chains.
    E.g.: Info Disclosure → Auth Bypass → RCE
    """
    @staticmethod
    def build_chains(findings: List[dict]) -> List[dict]:
        """
        Simple heuristic chain building.
        Groups and connects findings by severity and type.
        """
        chains = []
        # Group by severity/type
        critical = [f for f in findings if f.get("severity", "").lower() == "critical"]
        high = [f for f in findings if f.get("severity", "").lower() == "high"]
        info_leaks = [f for f in findings if "disclosure" in f.get("title", "").lower()
                      or "exposure" in f.get("title", "").lower()]

        # Info disclosure → higher severity chain
        for leak in info_leaks:
            for hf in high + critical:
                chains.append({
                    "chain_id": f"CHAIN-{len(chains)+1:03d}",
                    "title": f"{leak.get('title')} → {hf.get('title')}",
                    "steps": [
                        {"step": 1, "finding": leak.get("id"), "action": f"Use: {leak.get('title')} to gather intel"},
                        {"step": 2, "finding": hf.get("id"), "action": f"Exploit: {hf.get('title')}"},
                    ],
                    "combined_severity": "critical",
                    "description": "Info disclosure enables escalation to higher-severity finding",
                })

        # Single critical findings
        for cf in critical:
            if not any(cf in str(c) for c in chains):
                chains.append({
                    "chain_id": f"CHAIN-{len(chains)+1:03d}",
                    "title": cf.get("title", "Critical Finding"),
                    "steps": [{"step": 1, "finding": cf.get("id"), "action": f"Exploit: {cf.get('title')}"}],
                    "combined_severity": "critical",
                    "description": "Standalone critical finding",
                })

        return chains


# ── Debrief Engine ─────────────────────────────────────────────────────────────

class DebriefEngine:
    """
    After each phase, generates lessons learned → feeds next phase context.
    """
    @staticmethod
    def debrief(phase: str, results: dict, memory: MissionMemory) -> str:
        findings_text = "\n".join([
            f"- [{f.get('severity','?').upper()}] {f.get('title','?')}: {f.get('description','')[:100]}"
            for f in memory.findings[-10:]
        ])
        failed_text = "\n".join(memory.failed_paths[-10:])

        return (
            f"=== DEBRIEF: Phase '{phase}' Complete ===\n"
            f"Findings so far ({len(memory.findings)} total):\n{findings_text}\n\n"
            f"Failed paths:\n{failed_text}\n\n"
            f"Previous lessons learned:\n" + "\n".join(memory.lessons_learned[-5:]) + "\n"
            f"\nFor the next phase: focus on what the findings suggest, avoid repeating failed paths."
        )


# ── Coordinator Agent ──────────────────────────────────────────────────────────

class CoordinatorAgent(BaseSecurityAgent):
    """
    Master coordinator — decides the OODA loop strategy at each phase.
    Delegates to specialist agents. Synthesizes all findings.
    """

    def __init__(self, crew: "SecurityCrew"):
        super().__init__(name="Coordinator", temperature=0.2)
        self.crew = crew

    @property
    def system_prompt(self) -> str:
        return """You are a senior security architect coordinating a world-class AI pentesting crew.

YOUR TEAM:
- Recon Agent: OSINT, passive recon, attack surface mapping, crt.sh, DNS, JS analysis
- Terminal Agent: Command-line tools (nmap, nikto, nuclei, whatweb), chained recon
- Traffic Agent: HTTP traffic analysis, injection point detection, parameter pollution
- Scanner Agent: Multi-phase vuln scanning, CVE research, scan output correlation
- Fuzzer Agent: Dynamic fuzzing with context-aware payloads, WAF bypass
- Exploit Agent: Dynamic exploit development, PoC generation, chaining
- Verifier Agent: Multi-confirmation — findings only valid with 2+ independent confirmations

OODA LOOP (your operational model):
- Observe: Gather intel (Recon Agent + Tech fingerprint)
- Orient: Synthesize findings → understand attack surface
- Decide: Choose highest-value attack paths based on tech profile and findings
- Act: Delegate to specialists → observe results → loop

DELEGATION PHILOSOPHY:
- NEVER assign a generic scan — always include tech-stack context
- Run independent tasks in PARALLEL (recon + traffic analysis can run together)
- After each phase debrief: what worked? what failed? what's the priority next?
- Correlate findings — one agent's output is another's input
- If a phase produces nothing → pivot the strategy, don't repeat the same approach

SUCCESS: A fully documented, exploit-confirmed attack finding with PoC, or exhaustive coverage showing all vectors were tested."""

    async def create_strategy(self, target: str, objective: str, memory: MissionMemory) -> dict:
        """Create and return a comprehensive testing strategy."""
        prompt = f"""Target: {target}
Objective: {objective}
Tech Profile: {json.dumps(memory.tech_profile)[:800] if memory.tech_profile else 'Unknown — start with recon'}

Create a comprehensive penetration testing strategy for this SPECIFIC target.
Based on the tech profile (if available), prioritize attack vectors unique to this tech stack.

Return JSON:
{{
  "target": "{target}",
  "priority_attack_vectors": ["vector 1", "vector 2"],
  "phases": [
    {{
      "phase": "name",
      "agent": "agent name",
      "tasks": ["task 1"],
      "parallel_with": ["agent that can run simultaneously"],
      "priority": "high|medium|low",
      "tech_rationale": "why this matters for this specific tech stack"
    }}
  ],
  "risk_notes": "...",
  "estimated_duration": "X hours"
}}"""
        result = await self.ask(prompt)
        return {"strategy": result, "target": target}


# ── Security Crew ──────────────────────────────────────────────────────────────

class SecurityCrew:
    """
    Multi-agent security crew with OODA loop, MissionMemory, and parallel dispatch.
    """

    def __init__(self):
        # Instantiate all agents
        self.recon_agent = ReconAgent()
        self.terminal_agent = TerminalAgent()
        self.traffic_agent = TrafficAgent()
        self.scanner_agent = ScannerAgent()
        self.exploit_agent = ExploitAgent()
        self.fuzzer_agent = FuzzerAgent()
        self.verifier_agent = VerifierAgent()
        self.coordinator = CoordinatorAgent(self)

        self._agents: List[BaseSecurityAgent] = [
            self.coordinator, self.recon_agent, self.terminal_agent,
            self.traffic_agent, self.scanner_agent, self.exploit_agent,
            self.fuzzer_agent, self.verifier_agent,
        ]

        self._event_callbacks: List[Callable[[AgentEvent], None]] = []
        self.findings: List[dict] = []
        self.active_tasks: List[str] = []
        self.active_mission: Optional[MissionMemory] = None
        self.chain_builder = AttackChainBuilder()
        self.debrief_engine = DebriefEngine()

        # Wire all agent events to the crew relay
        for agent in self._agents:
            agent.on_event(self._relay_event)

    def _wire_mission_memory(self):
        """Share mission memory with all agents."""
        if self.active_mission:
            ctx = self.active_mission.to_context_dict()
            for agent in self._agents:
                agent.mission_memory = ctx

    # ── Public API ───────────────────────────────────────────────────────────

    async def analyze_target(self, target: str, objective: str = "Full penetration test") -> dict:
        """
        Full OODA autonomous security analysis workflow.
        """
        logger.info(f"[Crew] Mission start: {target} | {objective}")

        # Init mission memory
        self.active_mission = MissionMemory(target, objective)
        self._wire_mission_memory()

        # Init mission logger
        try:
            from tools.mission_logger import start_mission, get_active_mission
            log_paths = json.loads(start_mission(target, objective))
            mission_logger = get_active_mission()
            for agent in self._agents:
                agent.mission_logger = mission_logger
            self.emit_to_ws("mission_started", {
                "target": target, "objective": objective,
                "log": log_paths.get("log"), "report": log_paths.get("report")
            })
        except Exception as e:
            logger.warning(f"Mission logger init failed: {e}")
            mission_logger = None

        all_results = {}

        # ── OBSERVE: Recon Phase ──────────────────────────────────────────────
        self.active_mission.phase = "observe"
        self._wire_mission_memory()
        self.emit_to_ws("phase_change", {"phase": "OBSERVE - Reconnaissance"})
        logger.info("[Crew] OBSERVE: Running Recon Agent + Coordinator strategy")

        try:
            # Run recon and strategy creation in parallel
            recon_task = asyncio.create_task(self.recon_agent.run_full_recon(target))
            strategy_task = asyncio.create_task(
                self.coordinator.create_strategy(target, objective, self.active_mission)
            )
            recon_result, strategy = await asyncio.gather(recon_task, strategy_task)

            all_results["recon"] = recon_result
            all_results["strategy"] = strategy

            # Try to parse tech profile from recon result and store in mission memory
            try:
                tech_json_start = recon_result.find('{')
                tech_json_end = recon_result.rfind('}') + 1
                if tech_json_start != -1:
                    tech_data = json.loads(recon_result[tech_json_start:tech_json_end])
                    if "frameworks" in tech_data or "tech_profile" in tech_data:
                        self.active_mission.tech_profile = tech_data
            except Exception:
                pass

            debrief = self.debrief_engine.debrief("Observe", all_results, self.active_mission)
            self.active_mission.lessons_learned.append(debrief)

        except Exception as e:
            logger.error(f"[Crew] Observe phase error: {e}")
            all_results["recon_error"] = str(e)

        # ── ORIENT: Tech-Stack Analysis ───────────────────────────────────────
        self.active_mission.phase = "orient"
        self._wire_mission_memory()
        self.emit_to_ws("phase_change", {"phase": "ORIENT - Attack Surface Analysis"})
        logger.info("[Crew] ORIENT: Terminal recon + Traffic analysis (parallel)")

        try:
            terminal_task = asyncio.create_task(self.terminal_agent.run_recon(target))
            scan_plan_task = asyncio.create_task(self.scanner_agent.create_scan_plan(target))
            terminal_result, scan_plan = await asyncio.gather(terminal_task, scan_plan_task)

            all_results["terminal_recon"] = terminal_result
            all_results["scan_plan"] = scan_plan

            debrief = self.debrief_engine.debrief("Orient", all_results, self.active_mission)
            self.active_mission.lessons_learned.append(debrief)

        except Exception as e:
            logger.error(f"[Crew] Orient phase error: {e}")
            all_results["orient_error"] = str(e)

        # ── DECIDE: Fuzzing Phase ─────────────────────────────────────────────
        self.active_mission.phase = "decide"
        self._wire_mission_memory()
        self.emit_to_ws("phase_change", {"phase": "DECIDE - Fuzzing & Exploitation"})
        logger.info("[Crew] DECIDE: Fuzzer + Exploit agents")

        try:
            attack_surface_str = json.dumps(self.active_mission.attack_surface or {})
            fuzzer_task = asyncio.create_task(
                self.fuzzer_agent.fuzz_target(target, attack_surface_str)
            )
            scan_report_task = asyncio.create_task(
                self.scanner_agent.generate_report(self.findings)
            )
            fuzzer_result, scan_report = await asyncio.gather(fuzzer_task, scan_report_task)
            all_results["fuzzing"] = fuzzer_result
            all_results["scan_report"] = scan_report

            debrief = self.debrief_engine.debrief("Decide/Fuzz", all_results, self.active_mission)
            self.active_mission.lessons_learned.append(debrief)

        except Exception as e:
            logger.error(f"[Crew] Decide phase error: {e}")
            all_results["decide_error"] = str(e)

        # ── ACT: Verification + Report ────────────────────────────────────────
        self.active_mission.phase = "act"
        self._wire_mission_memory()
        self.emit_to_ws("phase_change", {"phase": "ACT - Verification & Report"})
        logger.info("[Crew] ACT: Verifying findings + Generating final report")

        # Build attack chains
        attack_chains = self.chain_builder.build_chains(self.findings)
        self.active_mission.attack_chains = attack_chains
        all_results["attack_chains"] = attack_chains

        # Generate final report via scanner agent
        try:
            final_report = await self.scanner_agent.generate_report(self.findings)
            all_results["final_report"] = final_report
        except Exception as e:
            all_results["report_error"] = str(e)

        # Mission logger final report
        if mission_logger:
            try:
                report_path = mission_logger.generate_report()
                all_results["report_paths"] = mission_logger.get_paths()
            except Exception:
                pass

        logger.info(f"[Crew] Mission complete: {target} | {len(self.findings)} findings")
        self.emit_to_ws("mission_complete", {
            "target": target,
            "findings_count": len(self.findings),
            "attack_chains": len(attack_chains),
        })

        return all_results

    async def analyze_request(self, request: dict) -> dict:
        return await self.traffic_agent.analyze_request(request)

    async def analyze_response(self, request: dict, response: dict) -> dict:
        return await self.traffic_agent.analyze_response(response, request)

    async def run_agent_task(self, agent_name: str, task: str, context: Optional[Dict] = None) -> str:
        agent = self._get_agent(agent_name)
        if not agent:
            raise ValueError(f"Unknown agent: {agent_name}. Available: {list(self._get_name_map().keys())}")
        self._wire_mission_memory()
        return await agent.run(task, context)

    async def craft_payload(self, vuln_type: str, context: dict) -> dict:
        return await self.exploit_agent.craft_payload(vuln_type, context)

    async def generate_poc(self, vulnerability: dict) -> str:
        return await self.exploit_agent.generate_poc(vulnerability)

    async def write_bug_report(self, finding: dict) -> str:
        return await self.exploit_agent.write_bug_report(finding)

    async def verify_finding(self, finding: dict) -> dict:
        return await self.verifier_agent.verify_finding(finding)

    def get_all_status(self) -> List[dict]:
        return [agent.get_info() for agent in self._agents]

    def get_attack_chains(self) -> List[dict]:
        if self.active_mission:
            return self.active_mission.attack_chains
        return []

    def get_mission_summary(self) -> dict:
        if not self.active_mission:
            return {"status": "no_active_mission"}
        return {
            "target": self.active_mission.target,
            "objective": self.active_mission.objective,
            "phase": self.active_mission.phase,
            "findings_count": len(self.findings),
            "attack_chains": len(self.active_mission.attack_chains),
            "elapsed": str(datetime.utcnow() - self.active_mission.start_time).split(".")[0],
            "lessons_learned_count": len(self.active_mission.lessons_learned),
        }

    # ── Events ───────────────────────────────────────────────────────────────

    def on_event(self, callback: Callable[[AgentEvent], None]):
        self._event_callbacks.append(callback)

    def emit_to_ws(self, event_type: str, data: Any):
        event = AgentEvent("SecurityCrew", event_type, data)
        self._relay_event(event)

    def _relay_event(self, event: AgentEvent):
        # Capture confirmed findings from agents
        if event.event_type == "task_completed" and isinstance(event.data, dict):
            finding_candidate = event.data.get("result", "")
            if "confirmed" in str(finding_candidate).lower()[:100]:
                self.findings.append({"agent": event.agent_name, "finding": event.data})
                if self.active_mission:
                    self.active_mission.findings = self.findings

        for cb in list(self._event_callbacks):
            try:
                cb(event)
            except Exception as e:
                logger.debug(f"Event relay error: {e}")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _get_name_map(self) -> dict:
        return {
            "terminal": self.terminal_agent,
            "traffic": self.traffic_agent,
            "scanner": self.scanner_agent,
            "exploit": self.exploit_agent,
            "recon": self.recon_agent,
            "fuzzer": self.fuzzer_agent,
            "verifier": self.verifier_agent,
            "coordinator": self.coordinator,
        }

    def _get_agent(self, name: str) -> Optional[BaseSecurityAgent]:
        return self._get_name_map().get(name.lower())


# Global crew instance
crew = SecurityCrew()
