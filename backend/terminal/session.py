"""
Terminal Session Manager
Manages pseudo-terminal (PTY) sessions for interactive shell access.
Works on Linux/macOS using ptyprocess; falls back to subprocess on Windows.
"""
import asyncio
import logging
import os
import platform
import subprocess
import threading
import uuid
from typing import Callable, Dict, Optional

logger = logging.getLogger("vulnmate.terminal.session")

try:
    import ptyprocess
    PTY_AVAILABLE = True
except ImportError:
    PTY_AVAILABLE = False

class TerminalSession:
    """Manages a single interactive shell session."""

    def __init__(self, session_id: Optional[str] = None):
        self.session_id = session_id or str(uuid.uuid4())
        self.process: Optional[subprocess.Popen] = None
        self.pty = None
        self.running: bool = False
        self.output_buffer: list[str] = []
        self._output_callbacks: list[Callable[[str], None]] = []
        self._reader_thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    # ── Public API ────────────────────────────────────────────────────────────

    async def start(self) -> bool:
        """Start the shell process."""
        if self.running:
            return True

        self._loop = asyncio.get_event_loop()

        try:
            if platform.system() != "Windows" and PTY_AVAILABLE:
                self.pty = ptyprocess.PtyProcessUnicode.spawn(['/bin/bash', '--login'])
                self.running = True
                self._reader_thread = threading.Thread(target=self._pty_read_loop, daemon=True)
                self._reader_thread.start()
                logger.info(f"Terminal session {self.session_id} started via PTY (PID={self.pty.pid})")
                return True
            else:
                if platform.system() == "Windows":
                    shell_cmd = ["cmd.exe"]
                else:
                    shell_cmd = ["/bin/bash", "--login"]

                self.process = subprocess.Popen(
                    shell_cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=0,
                )
                self.running = True
                self._reader_thread = threading.Thread(
                    target=self._read_output_loop, daemon=True
                )
                self._reader_thread.start()
                logger.info(f"Terminal session {self.session_id} started via subprocess (PID={self.process.pid})")
                return True

        except Exception as e:
            logger.error(f"Failed to start terminal session: {e}")
            self.running = False
            return False

    async def execute(self, command: str, timeout: float = 30.0) -> str:
        """Execute a command and return its output."""
        if not self.running:
            await self.start()

        if not self.running:
            raise RuntimeError("Terminal session not running")

        sentinel = f"__VULNMATE_DONE_{uuid.uuid4().hex}__"
        output_lines: list[str] = []
        done_event = asyncio.Event()

        def capture(line: str):
            if sentinel in line:
                if self._loop:
                    self._loop.call_soon_threadsafe(done_event.set)
            else:
                output_lines.append(line)

        self._output_callbacks.append(capture)

        try:
            if self.pty:
                full_cmd = f"{command}; echo {sentinel}\n"
                self.pty.write(full_cmd)
            else:
                if platform.system() == "Windows":
                    full_cmd = f"{command}\r\necho {sentinel}\r\n"
                else:
                    full_cmd = f"{command}; echo {sentinel}\n"
                self.process.stdin.write(full_cmd)
                self.process.stdin.flush()

            await asyncio.wait_for(done_event.wait(), timeout=timeout)
            return "\n".join(output_lines)

        except asyncio.TimeoutError:
            logger.warning(f"Command timed out after {timeout}s: {command[:80]}")
            return "\n".join(output_lines) + "\n[TIMEOUT]"
        finally:
            if capture in self._output_callbacks:
                self._output_callbacks.remove(capture)

    def write_raw(self, data: str):
        """Write raw data (keystrokes) to the terminal stdin."""
        if not self.running:
            return
        if self.pty:
            self.pty.write(data)
        elif self.process and self.process.stdin:
            self.process.stdin.write(data)
            self.process.stdin.flush()

    def on_output(self, callback: Callable[[str], None]):
        """Register a callback invoked on every output line."""
        self._output_callbacks.append(callback)

    def remove_output_callback(self, callback: Callable[[str], None]):
        if callback in self._output_callbacks:
            self._output_callbacks.remove(callback)

    async def stop(self):
        """Terminate the shell process."""
        self.running = False
        if self.pty:
            self.pty.terminate(force=True)
            self.pty = None
        elif self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
            except Exception:
                self.process.kill()
            self.process = None
        logger.info(f"Terminal session {self.session_id} stopped")

    # ── Internal ──────────────────────────────────────────────────────────────

    def _process_line(self, line: str):
        self.output_buffer.append(line)
        if len(self.output_buffer) > 1000:
            self.output_buffer.pop(0)
        for cb in list(self._output_callbacks):
            try:
                cb(line)
            except Exception as e:
                logger.debug(f"Output callback error: {e}")

    def _pty_read_loop(self):
        """Background thread: read from PTY."""
        buffer = ""
        try:
            while self.running and self.pty:
                try:
                    data = self.pty.read(4096)
                    if not data:
                        break
                    buffer += data
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        line = line.replace("\r", "")
                        self._process_line(line)
                except EOFError:
                    break
        except Exception as e:
            logger.debug(f"PTY read loop ended: {e}")
        finally:
            self.running = False

    def _read_output_loop(self):
        """Background thread: read lines from stdout."""
        assert self.process and self.process.stdout
        try:
            for line in self.process.stdout:
                line = line.rstrip("\n")
                self._process_line(line)
        except Exception as e:
            logger.debug(f"Reader loop ended: {e}")
        finally:
            self.running = False


class SessionManager:
    """Manages multiple terminal sessions."""

    def __init__(self):
        self._sessions: Dict[str, TerminalSession] = {}

    def create(self) -> TerminalSession:
        session = TerminalSession()
        self._sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> Optional[TerminalSession]:
        return self._sessions.get(session_id)

    async def destroy(self, session_id: str):
        session = self._sessions.pop(session_id, None)
        if session:
            await session.stop()

    def list_sessions(self) -> list[dict]:
        return [
            {"id": sid, "running": s.running}
            for sid, s in self._sessions.items()
        ]


# Global session manager instance
session_manager = SessionManager()
