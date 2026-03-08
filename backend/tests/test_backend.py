"""
Backend Unit Tests
Covers: Terminal session, sandbox, proxy, interceptor, repeater, agents
"""
import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch


# ── Terminal Tests ────────────────────────────────────────────────────────────

class TestCommandSandbox:
    def setup_method(self):
        from terminal.sandbox import CommandSandbox
        self.sandbox = CommandSandbox(safe_mode=False)

    def test_allows_standard_command(self):
        result = self.sandbox.validate('nmap -sV 127.0.0.1')
        assert 'nmap' in result

    def test_blocks_rm_rf(self):
        from terminal.sandbox import SecurityException
        with pytest.raises(SecurityException):
            self.sandbox.validate('rm -rf /')

    def test_blocks_mkfs(self):
        from terminal.sandbox import SecurityException
        with pytest.raises(SecurityException):
            self.sandbox.validate('mkfs.ext4 /dev/sda1')

    def test_blocks_fork_bomb(self):
        from terminal.sandbox import SecurityException
        with pytest.raises(SecurityException):
            self.sandbox.validate(':(){ :|:& };:')

    def test_safe_mode_blocks_non_whitelist(self):
        from terminal.sandbox import CommandSandbox, SecurityException
        sb = CommandSandbox(safe_mode=True)
        with pytest.raises(SecurityException):
            sb.validate('vim /etc/hosts')

    def test_safe_mode_allows_nmap(self):
        from terminal.sandbox import CommandSandbox
        sb = CommandSandbox(safe_mode=True)
        result = sb.validate('nmap -p 80 127.0.0.1')
        assert 'nmap' in result


# ── Interceptor Tests ─────────────────────────────────────────────────────────

class TestInterceptor:
    def setup_method(self):
        from proxy.interceptor import Interceptor
        self.interceptor = Interceptor()

    def test_disabled_pass_through(self):
        result = self.interceptor.intercept('GET', 'https://example.com', {})
        assert result is None

    def test_enabled_captures_request(self):
        self.interceptor.enable()
        req = self.interceptor.intercept('GET', 'https://example.com', {'Host': 'example.com'})
        assert req is not None
        assert req.method == 'GET'
        assert len(self.interceptor.queue) == 1

    def test_forward_removes_from_queue(self):
        self.interceptor.enable()
        req = self.interceptor.intercept('POST', 'https://example.com/api', {}, 'body')
        result = self.interceptor.forward(req.id)
        assert result['status'] == 'forwarded'
        assert len(self.interceptor.queue) == 0

    def test_drop_removes_from_queue(self):
        self.interceptor.enable()
        req = self.interceptor.intercept('DELETE', 'https://example.com/resource', {})
        result = self.interceptor.drop(req.id)
        assert result['status'] == 'dropped'
        assert len(self.interceptor.queue) == 0

    def test_event_callback_fires(self):
        events = []
        self.interceptor.on_event(lambda event, data: events.append(event))
        self.interceptor.enable()
        self.interceptor.intercept('GET', 'https://test.com', {})
        assert 'new_request' in events


# ── Repeater Tests ────────────────────────────────────────────────────────────

class TestRepeater:
    @pytest.mark.asyncio
    async def test_successful_get(self):
        from proxy.repeater import Repeater
        import httpx

        repeater = Repeater()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {'content-type': 'application/json'}
        mock_response.text = '{"ok": true}'
        mock_response.content = b'{"ok": true}'

        with patch.object(repeater._client, 'request', new=AsyncMock(return_value=mock_response)):
            result = await repeater.send('GET', 'https://example.com')
            assert result['response']['status_code'] == 200
            assert len(repeater.history) == 1

    @pytest.mark.asyncio
    async def test_history_cleared(self):
        from proxy.repeater import Repeater
        repeater = Repeater()
        repeater.history.append(MagicMock())
        repeater.clear_history()
        assert len(repeater.history) == 0


# ── Session Manager Tests ─────────────────────────────────────────────────────

class TestSessionManager:
    def test_create_and_get(self):
        from terminal.session import SessionManager
        mgr = SessionManager()
        session = mgr.create()
        assert mgr.get(session.session_id) is session

    def test_list_sessions(self):
        from terminal.session import SessionManager
        mgr = SessionManager()
        s1 = mgr.create()
        s2 = mgr.create()
        sessions = mgr.list_sessions()
        assert len(sessions) == 2

    @pytest.mark.asyncio
    async def test_destroy_session(self):
        from terminal.session import SessionManager
        mgr = SessionManager()
        session = mgr.create()
        sid = session.session_id
        await mgr.destroy(sid)
        assert mgr.get(sid) is None
