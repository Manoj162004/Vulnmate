"""
Base Security Agent
Common base class for all VulnMate AI agents.
Uses LangChain for tool execution and CrewAI for multi-agent orchestration.
"""
import logging
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("vulnmate.agents.base")

try:
    from langchain_openai import ChatOpenAI
    from langchain.memory import ConversationBufferWindowMemory
    from langchain.schema import SystemMessage
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    logger.warning("langchain-openai not installed. AI agents will run in mock mode.")


class AgentEvent:
    """Represents an event emitted by an agent."""
    def __init__(self, agent_name: str, event_type: str, data: Any):
        self.agent_name = agent_name
        self.event_type = event_type
        self.data = data

    def to_dict(self) -> dict:
        return {
            "agent": self.agent_name,
            "event": self.event_type,
            "data": self.data,
        }


class BaseSecurityAgent(ABC):
    """
    Abstract base for all VulnMate security agents.
    
    Each subclass implements:
    - system_prompt → defines agent's role/expertise
    - tools → list of callable tools the LLM can invoke
    - run(task) → executes the agent's main workflow
    """

    def __init__(
        self,
        name: str,
        model: str = "gpt-4",
        temperature: float = 0.2,
    ):
        self.name = name
        self.status: str = "idle"          # idle | running | error | completed
        self.task_count: int = 0
        self.success_count: int = 0
        self._event_callbacks: List[Callable[[AgentEvent], None]] = []

        if LANGCHAIN_AVAILABLE:
            import os
            self.llm = ChatOpenAI(
                model=model,
                temperature=temperature,
                openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            )
            self.memory = ConversationBufferWindowMemory(k=20)
        else:
            self.llm = None
            self.memory = None

    # ── To be implemented by subclasses ──────────────────────────────────────

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """Return the agent's system/role prompt."""
        ...

    async def run(self, task: str, context: Optional[Dict] = None) -> str:
        """Execute a task. Override in subclass for specific workflows."""
        self._set_status("running")
        self.task_count += 1
        self.emit("task_started", {"task": task})

        try:
            result = await self._execute(task, context or {})
            self.success_count += 1
            self._set_status("completed")
            self.emit("task_completed", {"result": result})
            return result
        except Exception as e:
            self._set_status("error")
            self.emit("task_error", {"error": str(e)})
            logger.error(f"[{self.name}] Task failed: {e}")
            return f"Agent {self.name} encountered an error: {e}"

    async def _execute(self, task: str, context: dict) -> str:
        """Default: asks the LLM directly with system prompt."""
        if not self.llm:
            return f"[MOCK] {self.name} would process: {task}"

        messages = [
            SystemMessage(content=self.system_prompt),
        ]
        if context:
            messages.append(SystemMessage(content=f"Context:\n{context}"))

        response = await self.llm.ainvoke(messages + [
            {"role": "user", "content": task}
        ])
        return response.content

    async def ask(self, prompt: str) -> str:
        """Quick LLM query without full task context."""
        if not self.llm:
            return f"[MOCK] Response to: {prompt}"
        response = await self.llm.ainvoke([
            SystemMessage(content=self.system_prompt),
            {"role": "user", "content": prompt}
        ])
        return response.content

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
        }
