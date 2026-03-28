"""
Base Security Agent — V4 ELITE AUTONOMOUS
==========================================
Embodies the Improve.md 'Intensive Hacker Mindset':
- 25-iteration no-surrender ReAct loop
- CriticEngine: post-failure analysis → better strategy
- StrategyAdapter: auto-switches vectors after 3 consecutive failures
- ToolMemory: tracks tested payloads, failed paths, successes
- Rich WebSocket events for full transparency
"""
import json
import logging
import os
import asyncio
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional
from datetime import datetime

from openai import AsyncOpenAI
from langchain.memory import ConversationBufferWindowMemory

logger = logging.getLogger("vulnmate.agents.base")

VERSION_TAG = "v4.0-elite-autonomous"

HACKER_MINDSET_PREFIX = """
╔══════════════════════════════════════════════════════════╗
║          ELITE AUTONOMOUS SECURITY AGENT — V4            ║
╚══════════════════════════════════════════════════════════╝

OPERATIONAL DIRECTIVES (NON-NEGOTIABLE):
▸ You operate with INTENSIVE HACKER MINDSET — never surrender after a single failure.
▸ Each failure is INTELLIGENCE. Analyze WHY it failed, update your model, try again.
▸ Think creatively and offensively. If the obvious fails, go sideways.
▸ Use depth over breadth — one confirmed vector beats ten superficial hits.
▸ Always attempt: different payloads → encoding variants → header manipulation →
  parameter pollution → different tools → increasing depth → new attack surface.
▸ A finding is ONLY valid when reproducible and confirmed multiple ways.
▸ You are NOT a passive assistant. You are persistent, adaptive, analytical, creative.
▸ You think like a real attacker operating within authorized boundaries.

EXECUTION MODEL (MANDATORY):
1. Analyze current state
2. Choose the BEST next action
3. Execute via available tools
4. Evaluate results critically
5. If unsuccessful → WHY? → refined strategy → retry with variation
REPEAT until vulnerability confirmed OR all meaningful paths exhausted.
"""


# ── Tool Memory ────────────────────────────────────────────────────────────────

class ToolMemory:
    """
    Per-session memory of what has been tried, what worked, what failed.
    Prevents dumb repetition. Enables strategy refinement.
    """
    def __init__(self):
        self.tested_endpoints: List[str] = []
        self.tested_payloads: Dict[str, List[str]] = {}  # endpoint -> [payloads]
        self.failed_strategies: List[str] = []
        self.successful_patterns: List[dict] = []
        self.tech_profile: Optional[dict] = None
        self.consecutive_failures: int = 0
        self.total_iterations: int = 0

    def record_attempt(self, endpoint: str, payload: str):
        self.tested_endpoints.append(endpoint)
        if endpoint not in self.tested_payloads:
            self.tested_payloads[endpoint] = []
        self.tested_payloads[endpoint].append(payload)

    def record_failure(self, strategy: str):
        self.failed_strategies.append(strategy)
        self.consecutive_failures += 1

    def record_success(self, pattern: dict):
        self.successful_patterns.append(pattern)
        self.consecutive_failures = 0

    def was_payload_tried(self, endpoint: str, payload: str) -> bool:
        return payload in self.tested_payloads.get(endpoint, [])

    def get_summary(self) -> str:
        return (
            f"Tested {len(self.tested_endpoints)} endpoints, "
            f"{sum(len(v) for v in self.tested_payloads.values())} payloads. "
            f"Consecutive failures: {self.consecutive_failures}. "
            f"Successful patterns: {len(self.successful_patterns)}. "
            f"Failed strategies: {self.failed_strategies[-5:]}"
        )


# ── Critic Engine ──────────────────────────────────────────────────────────────

class CriticEngine:
    """
    Post-failure analysis engine.
    Asks the LLM: why did this fail? What assumption was wrong? Better strategy?
    """
    def __init__(self, client: AsyncOpenAI, model: str, temperature: float):
        self.client = client
        self.model = model
        self.temperature = temperature

    async def analyze_failure(
        self,
        failed_action: str,
        tool_result: str,
        memory: ToolMemory,
        tech_profile: Optional[dict] = None,
    ) -> str:
        """
        Run post-failure critic analysis. Returns a refined strategy string.
        """
        prompt = f"""You are a CRITIC reviewing a failed penetration testing action.

FAILED ACTION:
{failed_action}

RESULT/RESPONSE:
{str(tool_result)[:2000]}

CURRENT MEMORY STATE:
{memory.get_summary()}

TECH PROFILE (if known):
{json.dumps(tech_profile, indent=2)[:1000] if tech_profile else "Not yet fingerprinted"}

Perform a rapid failure analysis:
1. WHY did this fail? (WAF block? Wrong parameter? Bad payload format? Wrong endpoint? Off-target assumption?)
2. WHAT assumption was wrong?
3. What ALTERNATIVE technique or attack vector should we try next?
4. Are there any encoding variations or bypass techniques not yet attempted?
5. Is there a completely different attack surface we should pivot to?

Return a concise, actionable NEXT STRATEGY (2-3 sentences max). Be specific. Think offensively."""

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an elite penetration tester performing rapid failure analysis to refine your attack strategy."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
            )
            return response.choices[0].message.content or "No analysis returned."
        except Exception as e:
            return f"Critic analysis failed: {e}. Pivot to a completely different approach."


# ── Strategy Adapter ───────────────────────────────────────────────────────────

class StrategyAdapter:
    """
    When consecutive failures exceed threshold, inject a strategy switch directive
    into the next iteration message.
    """
    SWITCH_THRESHOLD = 3
    SWITCH_DIRECTIVES = [
        "STRATEGY SWITCH: Pivot to a completely different attack vector. Stop trying variations of the same approach.",
        "STRATEGY SWITCH: Try attacking a different parameter, endpoint, or protocol entirely.",
        "STRATEGY SWITCH: Step back and reassess the entire attack surface. What haven't you tested yet?",
        "STRATEGY SWITCH: Focus on logic flaws, authentication bypasses, or IDOR instead of injection.",
        "STRATEGY SWITCH: Try passive fingerprinting and enumeration before aggressive exploitation.",
        "STRATEGY SWITCH: Attempt chaining multiple low-severity findings for escalation.",
        "STRATEGY SWITCH: Research online for known vulnerabilities specific to this tech stack.",
    ]

    def __init__(self):
        self._switch_count = 0

    def should_switch(self, memory: ToolMemory) -> bool:
        return memory.consecutive_failures >= self.SWITCH_THRESHOLD

    def get_switch_directive(self) -> str:
        directive = self.SWITCH_DIRECTIVES[self._switch_count % len(self.SWITCH_DIRECTIVES)]
        self._switch_count += 1
        return directive


# ── Agent Event ────────────────────────────────────────────────────────────────

class AgentEvent:
    def __init__(self, agent_name: str, event_type: str, data: Any):
        self.agent_name = agent_name
        self.event_type = event_type
        self.data = data
        self.timestamp = datetime.utcnow().isoformat()

    def to_dict(self) -> dict:
        return {
            "agent": self.agent_name,
            "event": self.event_type,
            "data": self.data,
            "timestamp": self.timestamp,
        }


# ── Base Security Agent ────────────────────────────────────────────────────────

class BaseSecurityAgent(ABC):
    """
    Elite autonomous base agent.
    All specialist agents inherit from this.
    """
    def __init__(
        self,
        name: str,
        model: str = None,
        temperature: float = 0.2,
        tools: List[Dict] = None,
    ):
        self.name = name
        self.tools = tools or []

        env_model = os.getenv("DEFAULT_MODEL")
        base_url = os.getenv("OPENAI_BASE_URL")

        if not base_url and (env_model == "gpt-4" or model == "gpt-4"):
            logger.warning(f"[{name}] gpt-4 on OpenAI endpoint. Forcing 'gpt-4o-mini'.")
            env_model = "gpt-4o-mini"
            if model == "gpt-4":
                model = None

        self.model = model or env_model or "gpt-4o-mini"
        self.temperature = temperature
        self.status: str = "idle"
        self.task_count: int = 0
        self.success_count: int = 0
        self._event_callbacks: List[Callable[[AgentEvent], None]] = []

        self.client = AsyncOpenAI(
            api_key=os.getenv("OPENAI_API_KEY", ""),
            base_url=base_url if base_url else None,
            timeout=120.0,  # Increased for longer recon tasks
        )
        self.memory = ConversationBufferWindowMemory(k=30)  # Larger window

        # Elite components
        self.tool_memory = ToolMemory()
        self.critic = CriticEngine(self.client, self.model, self.temperature)
        self.strategy_adapter = StrategyAdapter()

        # Mission memory reference (set by orchestrator when available)
        self.mission_memory: Optional[dict] = None
        # Mission logger reference (set by orchestrator)
        self.mission_logger = None

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """Return the agent's role-specific system prompt (appended to hacker mindset prefix)."""
        ...

    def _build_full_system_prompt(self) -> str:
        return HACKER_MINDSET_PREFIX + "\n\n" + self.system_prompt

    async def run(self, task: str, context: Optional[Dict] = None) -> str:
        """
        Elite autonomous ReAct loop.
        25 iterations, critic after failures, strategy switching, no surrender.
        """
        self._set_status("running")
        self.task_count += 1
        self.emit("task_started", {"task": task})
        self._log(f"Task started: {task[:100]}")

        messages = [
            {"role": "system", "content": self._build_full_system_prompt()},
        ]

        # Inject tech profile from mission memory if available
        if self.mission_memory and self.mission_memory.get("tech_profile"):
            tp = self.mission_memory["tech_profile"]
            messages.append({
                "role": "system",
                "content": f"TECH PROFILE (fingerprinted target):\n{json.dumps(tp, indent=2)[:1500]}\nUse this to tailor your attack strategy to this specific tech stack."
            })

        # Inject context
        if context:
            messages.append({"role": "system", "content": f"Additional Context:\n{json.dumps(context, indent=2)[:1000]}"})

        messages.append({"role": "user", "content": task})

        max_iterations = 25
        last_tool_name = None
        last_tool_result = None

        try:
            for iteration in range(1, max_iterations + 1):
                self.tool_memory.total_iterations = iteration
                self.emit("iteration_update", {
                    "iteration": iteration,
                    "max": max_iterations,
                    "memory": self.tool_memory.get_summary()
                })
                logger.info(f"[{self.name}] Iteration {iteration}/{max_iterations}")

                # Strategy switch injection after consecutive failures
                if self.strategy_adapter.should_switch(self.tool_memory):
                    directive = self.strategy_adapter.get_switch_directive()
                    logger.warning(f"[{self.name}] {directive}")
                    messages.append({"role": "system", "content": f"\n⚠️ {directive}\n"})
                    self.tool_memory.consecutive_failures = 0
                    self.emit("strategy_switch", {"directive": directive, "iteration": iteration})

                # Build API call kwargs
                kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": self.temperature,
                }
                if self.tools:
                    kwargs["tools"] = self.tools

                response = await self.client.chat.completions.create(**kwargs)
                message = response.choices[0].message
                messages.append(message)

                # No tool calls → final answer
                if not message.tool_calls:
                    result = message.content or "Task completed with no final text."
                    self.success_count += 1
                    self._set_status("completed")
                    self.emit("task_completed", {"result": result})
                    self._log(f"Task completed after {iteration} iterations.")
                    return result

                # Process tool calls
                any_success = False
                for tool_call in message.tool_calls:
                    tool_name = tool_call.function.name
                    try:
                        tool_args = json.loads(tool_call.function.arguments)
                    except json.JSONDecodeError:
                        tool_args = {}

                    self.emit("tool_call", {"tool": tool_name, "args": tool_args})
                    logger.info(f"[{self.name}] → Tool: {tool_name}({str(tool_args)[:80]})")

                    from tools import TOOL_MAP
                    tool_result = await self._execute_tool(tool_name, tool_args, TOOL_MAP)

                    last_tool_name = tool_name
                    last_tool_result = tool_result

                    logger.info(f"[{self.name}] ← Result: {str(tool_result)[:120]}")
                    self.emit("tool_result", {"tool": tool_name, "result": str(tool_result)[:500]})

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_name,
                        "content": str(tool_result),
                    })

                    # Detect failure signals in tool output
                    result_str = str(tool_result).lower()
                    failure_signals = ["error:", "blocked", "filtered", "forbidden", "not found", "timeout", "exception"]
                    is_failure = any(sig in result_str for sig in failure_signals)

                    if is_failure:
                        self.tool_memory.record_failure(f"{tool_name}: {str(tool_args)[:80]}")
                        # Run critic analysis
                        critic_analysis = await self.critic.analyze_failure(
                            failed_action=f"{tool_name}({tool_args})",
                            tool_result=tool_result,
                            memory=self.tool_memory,
                            tech_profile=self.mission_memory.get("tech_profile") if self.mission_memory else None,
                        )
                        logger.info(f"[{self.name}] Critic: {critic_analysis}")
                        self.emit("critic_fired", {"analysis": critic_analysis, "iteration": iteration})
                        # Inject analysis as guidance into conversation
                        messages.append({
                            "role": "system",
                            "content": f"🔬 CRITIC ANALYSIS (iteration {iteration}):\n{critic_analysis}"
                        })
                    else:
                        any_success = True
                        self.tool_memory.record_success({
                            "tool": tool_name,
                            "args": tool_args,
                            "result_preview": str(tool_result)[:200]
                        })

            # Exhausted iterations
            exhausted_msg = (
                f"[{self.name}] Reached max iterations ({max_iterations}). "
                "All meaningful strategies exhausted. Returning best findings so far."
            )
            self._set_status("exhausted")
            self.emit("max_iterations_reached", {"message": exhausted_msg})
            self._log(exhausted_msg)
            return exhausted_msg

        except Exception as e:
            self._set_status("error")
            self.emit("task_error", {"error": str(e)})
            logger.error(f"[{self.name}] Run failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return f"Agent {self.name} encountered an error: {e}"

    async def _execute_tool(self, tool_name: str, tool_args: dict, tool_map: dict) -> str:
        """Execute a tool from the tool map with error handling."""
        if tool_name not in tool_map:
            return f"Error: Tool '{tool_name}' is not registered. Available tools: {list(tool_map.keys())}"
        tool_func = tool_map[tool_name]
        try:
            if asyncio.iscoroutinefunction(tool_func):
                return await tool_func(**tool_args)
            else:
                loop = asyncio.get_event_loop()
                return await loop.run_in_executor(None, lambda: tool_func(**tool_args))
        except TypeError as e:
            return f"Tool argument error for '{tool_name}': {e}"
        except Exception as e:
            return f"Tool execution error for '{tool_name}': {e}"

    async def ask(self, prompt: str, system_addon: str = "") -> str:
        """One-off query without tool loop."""
        try:
            sys_content = self._build_full_system_prompt()
            if system_addon:
                sys_content += f"\n\n{system_addon}"
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": sys_content},
                    {"role": "user", "content": prompt}
                ],
                temperature=self.temperature,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"[{self.name}] Ask failed: {e}")
            raise

    async def _execute(self, task: str, context: dict) -> str:
        """Legacy compat."""
        return await self.run(task, context)

    # ── Events & Status ───────────────────────────────────────────────────────

    def on_event(self, callback: Callable[[AgentEvent], None]):
        self._event_callbacks.append(callback)

    def emit(self, event_type: str, data: Any):
        event = AgentEvent(self.name, event_type, data)
        for cb in list(self._event_callbacks):
            try:
                cb(event)
            except Exception as e:
                logger.debug(f"Event callback error: {e}")

    def _set_status(self, status: str):
        self.status = status
        self.emit("status_changed", {"status": status})

    def _log(self, message: str):
        """Emit to mission logger if available."""
        if self.mission_logger:
            try:
                self.mission_logger.log_event(
                    phase=self.status,
                    agent=self.name,
                    action="info",
                    result=message,
                )
            except Exception:
                pass

    def get_info(self) -> dict:
        return {
            "name": self.name,
            "status": self.status,
            "task_count": self.task_count,
            "success_count": self.success_count,
            "success_rate": (
                round(self.success_count / self.task_count * 100, 1)
                if self.task_count > 0 else 0
            ),
            "current_iteration": self.tool_memory.total_iterations,
            "consecutive_failures": self.tool_memory.consecutive_failures,
            "strategies_failed": len(self.tool_memory.failed_strategies),
        }
