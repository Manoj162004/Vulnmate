"""
Command Sandbox
Validates and filters terminal commands for security.
"""
import re
import shlex
import logging
from typing import Optional

logger = logging.getLogger("vulnmate.terminal.sandbox")


class SecurityException(Exception):
    """Raised when a command violates sandboxing rules."""
    pass


class CommandSandbox:
    """
    Validates shell commands before execution.
    
    Operates in two modes:
    - safe_mode=True  → Only allow explicitly whitelisted security tools
    - safe_mode=False → Block only the most dangerous destructive patterns
    """

    # ── Dangerous patterns (always blocked) ─────────────────────────────────
    DANGEROUS_PATTERNS = [
        r"rm\s+-rf\s+/",
        r"mkfs",
        r"dd\s+if=",
        r"format\s+[a-z]:",               # Windows format drive
        r">\s*/dev/sda",
        r":\(\)\s*\{",                     # Fork bomb
        r"chmod\s+777\s+/",
        r"mv\s+/etc",
        r">\s*/etc/passwd",
        r">\s*/etc/shadow",
        r"shred\s+",
        r"fdisk\s+",
        r"parted\s+",
        r"deltree",                        # Windows
        r"rd\s+/s\s+/q\s+[a-z]:\\\\",    # Windows rmdir
    ]

    # ── Shell operators that chain/inject (blocked in safe mode) ─────────────
    INJECTION_PATTERNS = [
        r";\s*rm",
        r"&&\s*rm",
        r"\|\s*wget",
        r"\|\s*curl.*sh",
        r"\$\(",
        r"`[^`]+`",
    ]

    # ── Allowed tools in safe mode ───────────────────────────────────────────
    ALLOWED_COMMANDS = {
        # Recon
        "nmap", "masscan", "zmap", "dmitry", "recon-ng", "theharvester",
        "amass", "subfinder", "assetfinder", "dnsx", "httpx", "whatweb",
        "wafw00f", "wapiti", "nikto", "gobuster", "dirb", "dirsearch",
        "feroxbuster", "ffuf", "wfuzz",
        # Network
        "netstat", "ss", "ping", "traceroute", "whois", "dig", "nslookup",
        "nc", "netcat", "curl", "wget", "telnet", "ftp", "ssh", "scp",
        # Analysis
        "grep", "awk", "sed", "cut", "sort", "uniq", "wc", "head", "tail",
        "cat", "less", "more", "find", "locate", "file", "strings",
        "xxd", "hexdump", "od",
        # Exploitation / Testing
        "sqlmap", "hydra", "medusa", "john", "hashcat", "crunch",
        "aircrack-ng", "airodump-ng", "aireplay-ng",
        "msfconsole", "msfvenom",
        "xsser", "commix", "beef-xss",
        # Info
        "ls", "dir", "pwd", "whoami", "id", "uname", "hostname",
        "ifconfig", "ip", "arp", "route", "ps", "top", "echo", "env",
        "python", "python3", "pip", "pip3",
        # Package management (in non-safe mode)
        "apt", "apt-get", "yum", "dnf", "pacman", "brew",
    }

    def __init__(self, safe_mode: bool = False):
        self.safe_mode = safe_mode
        self._dangerous_res = [re.compile(p, re.IGNORECASE) for p in self.DANGEROUS_PATTERNS]
        self._injection_res  = [re.compile(p, re.IGNORECASE) for p in self.INJECTION_PATTERNS]

    def validate(self, command: str, override_safe_mode: Optional[bool] = None) -> str:
        """
        Validate command. Returns sanitized command or raises SecurityException.
        
        Args:
            command: Shell command string.
            override_safe_mode: Override instance safe_mode if provided.
        """
        effective_safe = self.safe_mode if override_safe_mode is None else override_safe_mode
        command = command.strip()

        if not command:
            raise SecurityException("Empty command")

        # 1. Always-blocked dangerous patterns
        for pattern in self._dangerous_res:
            if pattern.search(command):
                logger.warning(f"[BLOCKED] Dangerous pattern in: {command[:60]}")
                raise SecurityException(f"Command blocked: matches dangerous pattern")

        # 2. Injection protection in safe mode
        if effective_safe:
            for pattern in self._injection_res:
                if pattern.search(command):
                    logger.warning(f"[BLOCKED] Injection attempt: {command[:60]}")
                    raise SecurityException("Command injection pattern detected")

            # 3. Whitelist check in safe mode
            try:
                parts = shlex.split(command)
                base_cmd = parts[0].lower() if parts else ""
                # Strip path prefix (e.g., /usr/bin/nmap → nmap)
                base_cmd = base_cmd.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]

                if base_cmd not in self.ALLOWED_COMMANDS:
                    raise SecurityException(
                        f"Command '{base_cmd}' is not in the allowed list. "
                        f"Disable safe mode to run arbitrary commands."
                    )
            except ValueError:
                raise SecurityException("Could not parse command safely")

        logger.debug(f"[ALLOWED] Command: {command[:80]}")
        return command

    # Alias for backward compatibility
    sanitize = validate
