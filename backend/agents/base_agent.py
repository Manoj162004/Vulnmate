"""
Base Security Agent
Common base class for all VulnMate AI agents.
Uses LangChain for tool execution and CrewAI for multi-agent orchestration.
"""
import logging
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger("vulnmate.agents.base")

import os
import httpx
from openai import AsyncOpenAI
from langchain.memory import ConversationBufferWindowMemory
LANGCHAIN_AVAILABLE = True

VERSION_TAG = "v2.1-no-proxy"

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
        model: str = None,
        temperature: float = 0.2,
    ):
        self.name = name
        
        # Load config from env
        env_model = os.getenv("DEFAULT_MODEL")
        base_url = os.getenv("OPENAI_BASE_URL") # Can be used for Groq, Ollama, etc.
        
        # Safety for OpenAI specifically: Force gpt-4o-mini if gpt-4 is detected on default OpenAI endpoint
        if not base_url and (env_model == "gpt-4" or model == "gpt-4"):
            logger.warning(f"[{name}] gpt-4 detected on OpenAI endpoint. Forcing 'gpt-4o-mini' to avoid 404.")
            env_model = "gpt-4o-mini"
            if model == "gpt-4": model = None

        self.model = model or env_model or "gpt-4o-mini"
        self.temperature = temperature
        self.status: str = "idle"          # idle | running | error | completed
        self.task_count: int = 0
        self.success_count: int = 0
        self._event_callbacks: List[Callable[[AgentEvent], None]] = []

        # Initialize raw OpenAI-compatible client
        logger.info(f"[{name}] {VERSION_TAG} | Connecting to: {base_url or 'OpenAI Default'}")
        self.client = AsyncOpenAI(
            api_key=os.getenv("OPENAI_API_KEY", ""),
            base_url=base_url if base_url else None,
            timeout=30.0
        )
        self.memory = ConversationBufferWindowMemory(k=20)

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
        if not self.client.api_key:
            logger.error(f"[{self.name}] OPENAI_API_KEY is missing!")
            return f"[MOCK] {self.name} would process: {task}"

        masked_key = f"{self.client.api_key[:6]}...{self.client.api_key[-4:]}" if self.client.api_key else "None"
        logger.info(f"[{self.name}] {VERSION_TAG} | AI Request | Model: {self.model} | BaseURL: {self.client.base_url} | Key: {masked_key}")

        messages = [
            {"role": "system", "content": self.system_prompt},
        ]
        if context:
            messages.append({"role": "system", "content": f"Context:\n{context}"})

        messages.append({"role": "user", "content": task})

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"[{self.name}] API call failed (Model: {self.model}): {e}")
            import traceback
            logger.error(traceback.format_exc())
            raise

    async def ask(self, prompt: str) -> str:
        """Quick LLM query without full task context."""
        if not self.client.api_key:
            return f"[MOCK] Response to: {prompt}"
        
        logger.info(f"[{self.name}] Final model for quick query: {self.model}")
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=self.temperature,
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"[{self.name}] API call failed (ask) with model {self.model}: {e}")
            raise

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
