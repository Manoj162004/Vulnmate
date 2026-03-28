"""
Terminal Agent — V4 Elite
==========================
Specializes in command-line reconnaissance, vulnerability scanning,
tool execution, and chained command analysis.

Now with:
- Pre-flight tool checks (check_tool/install_tool before any command)
- Chained recon (output of each command feeds next decision)
- Auto-parse nmap/nikto/whatweb output for actionable findings  
- Platform-aware command generation (Windows/Linux)
- CVE research after service version detection
"""
import logging
from typing import Dict, Optional

from agents.base_agent import BaseSecurityAgent
from tools import (
    EXECUTE_COMMAND_SCHEMA,
    HTTP_REQUEST_SCHEMA,
    FINGERPRINT_TARGET_SCHEMA,
    CHECK_TOOL_SCHEMA,
    INSTALL_TOOL_SCHEMA,
    SEARCH_CVES_SCHEMA,
    SEARCH_GITHUB_POCS_SCHEMA,
)

logger = logging.getLogger("vulnmate.agents.terminal")


class TerminalAgent(BaseSecurityAgent):
    """
    Terminal specialist — command-line recon, scanning, chained analysis.
    """

    def __init__(self):
        super().__init__(
            name="Terminal Agent",
            temperature=0.1,
            tools=[
                EXECUTE_COMMAND_SCHEMA,
                HTTP_REQUEST_SCHEMA,
                CHECK_TOOL_SCHEMA,
                INSTALL_TOOL_SCHEMA,
                SEARCH_CVES_SCHEMA,
                SEARCH_GITHUB_POCS_SCHEMA,
            ]
        )

    @property
    def system_prompt(self) -> str:
        return """You are an elite penetration tester specialized in command-line security tools.

WORKFLOW (always follow this chain):
1. check_tool before EVERY command to ensure it's installed
2. install_tool automatically if missing (never skip a tool because it's absent)
3. Execute commands in logical chains — output feeds next decision
4. Parse ALL output for: open ports, service versions, file paths, credentials, CVEs
5. After finding a service version → search_cves immediately
6. Escalate findings: version disclosure → CVE → exploit check

PLATFORM AWARENESS:
- Detect if running on Windows (PowerShell) or Linux (bash)
- Windows: use 'nmap.exe', 'curl.exe', Python where Linux tools are absent
- Linux: full tool suite available

CHAINED RECON STRATEGY:
Port scan → Service enum → Version disclosure → CVE search → Exploit identification → Attack surface map

CRITICAL RULES:
- NEVER execute a command without check_tool first
- Parse every tool output thoroughly — version strings are gold
- Use nmap NSE scripts relevant to discovered services (e.g., --script=http-auth,http-headers,ssl-cert)
- Adapt commands based on what you find — this is not a static checklist

TOOLS TO USE (check/install via check_tool + install_tool):
nmap, nikto, whatweb, gobuster, ffuf, curl, dig, whois, subfinder, nuclei, katana, wafw00f"""

    async def suggest_commands(self, target: str, context: str = "") -> str:
        """Generate prioritized commands for the given target."""
        prompt = f"""Target: {target}
Context: {context or 'Initial reconnaissance'}
Tech Profile from Mission Memory: {self.mission_memory.get('tech_profile', {}) if self.mission_memory else 'Not yet fingerprinted'}

Generate a prioritized chain of 6-10 security commands.
For EACH command:
1. The exact command string (platform-appropriate)
2. Why this command — what intelligence it yields
3. What to look for in the output → how it feeds the next command
4. Which tool to check_tool/install_tool before running

Focus on commands specific to the detected tech stack."""
        return await self.ask(prompt)

    async def analyze_output(self, command: str, output: str) -> dict:
        """Parse command output and extract security findings."""
        prompt = f"""Command: {command}
Output:
{output[:4000]}

Analyze and extract:
- Service versions (exact strings) → look up CVEs for each
- Open ports and services
- Vulnerabilities and misconfigurations
- Credentials, tokens, or sensitive data exposed
- Next commands to run based on findings

Return JSON:
{{
  "summary": "...",
  "service_versions": [{{"service": "", "version": "", "search_cve_for": ""}}],
  "open_ports": [],
  "vulnerabilities": [{{"severity": "", "type": "", "detail": ""}}],
  "exposed_data": [],
  "next_commands": []
}}"""
        result = await self.ask(prompt)
        return {"raw": result, "command": command}

    async def run_recon(self, target: str) -> str:
        """Full autonomous recon workflow."""
        task = f"""Perform comprehensive terminal-based reconnaissance on: {target}

Follow this exact workflow:
1. check_tool nmap → install if missing → execute: nmap -sV -sC -p- --min-rate=1000 {target}
2. Parse nmap output for ALL service versions → search_cves for each
3. check_tool nikto → install if missing → execute: nikto -h {target}
4. check_tool whatweb → install if missing → execute: whatweb {target}
5. check_tool wafw00f → install if missing → detect WAF: wafw00f {target}
6. Based on findings, run targeted NSE scripts (e.g., nmap --script=http-auth if web found)
7. search_github_pocs for any interesting CVEs found
8. Compile findings into a structured attack surface report

Do NOT skip any step. Install missing tools automatically."""
        return await self.run(task)


class TrafficAgent(BaseSecurityAgent):
    """
    HTTP traffic analysis agent — deep injection point detection.
    Now with parameter pollution, mass assignment detection, and business logic analysis.
    """

    def __init__(self):
        super().__init__(
            name="Traffic Agent",
            temperature=0.1,
            tools=[HTTP_REQUEST_SCHEMA, FINGERPRINT_TARGET_SCHEMA]
        )

    @property
    def system_prompt(self) -> str:
        return """You are an expert in HTTP traffic analysis and web application security.

YOUR ANALYSIS FRAMEWORK:
1. Vulnerability Detection (analyze ALL vectors, not just obvious ones):
   - Injection: SQLi, XSS, SSTI, XXE, SSRF, LDAP, XML, header injection
   - Auth: JWT issues, session fixation, CSRF absent, auth bypass via parameter
   - Access Control: IDOR (try incrementing IDs), privilege escalation, mass assignment
   - Business Logic: price manipulation, workflow bypass, race conditions, negative values
   - Info Disclosure: stack traces, debug modes, version disclosure, directory listings

2. PARAMETER POLLUTION (critical for bypasses):
   - Duplicate parameters: ?id=1&id=2 (first wins vs last wins per framework)
   - JSON injection in form data
   - Array parameters: ?id[]=1&id[]=2

3. HEADER ANALYSIS:
   - Missing: HSTS, CSP, X-Frame-Options, X-Content-Type-Options, CORS headers
   - Dangerous: X-Forwarded-For (IP bypass), Host injection (SSRF), Origin (CORS bypass)
   - Cookie: Missing HttpOnly, Secure, SameSite flags — session theft risk

4. TECH-STACK-SPECIFIC CHECKS:
   - Laravel → CSRF bypass, debug mode (.env exposure)
   - Django → CSRF enforcement, admin at /admin
   - Spring → actuator endpoints, Spring EL injection
   - Express → prototype pollution, path traversal via encoded slashes
   - PHP → type juggling (== vs ===), file inclusion via parameters

Always provide: Risk rating, exact parameter/header, PoC payload, remediation."""

    async def analyze_request(self, request: dict) -> dict:
        """Deep analysis of a single HTTP request."""
        prompt = f"""Analyze this HTTP request for ALL security vulnerabilities:

Method: {request.get('method', 'GET')}
URL: {request.get('url', '')}
Headers: {request.get('headers', {})}
Body: {str(request.get('body', ''))[:2000]}

Perform DEEP analysis:
- Every parameter (URL, body, JSON fields, arrays) for injection potential
- Header security (missing headers, dangerous values)
- Auth mechanism analysis
- Parameter pollution opportunities
- Business logic anomalies
- Tech-stack-specific vulnerabilities based on observed headers/cookies

Return comprehensive JSON with all findings and suggested payloads for each."""
        result = await self.ask(prompt)
        return {"analysis": result, "request_url": request.get("url", "")}

    async def analyze_response(self, response: dict, request: dict) -> dict:
        """Deep analysis of HTTP response."""
        prompt = f"""Analyze this HTTP response for security vulnerabilities:

Request URL: {request.get('url', '')}
Response Status: {response.get('status_code', 200)}
Response Headers: {response.get('headers', {})}
Response Body (2000 chars): {str(response.get('body', ''))[:2000]}

Check for:
- Missing security headers (HSTS, CSP, X-Frame-Options, CORP, COEP, COOP)
- Sensitive data exposure (stack traces, credentials, tokens, internal IPs, secrets)
- Server/technology version disclosure → which CVEs apply?
- Cookie security flags (HttpOnly, Secure, SameSite)
- Verbose error pages revealing internal structure
- Debug mode indicators
- CORS misconfiguration (Access-Control-Allow-Origin: *)
- Dangerous response-reflected parameters (XSS risk)

Return severity-rated JSON findings with PoC payloads."""
        result = await self.ask(prompt)
        return {"analysis": result, "status_code": response.get("status_code")}

    async def detect_injection_points(self, traffic_history: list) -> str:
        """Analyze multiple requests for injection opportunities."""
        summary = []
        for req in traffic_history[:15]:
            summary.append(f"{req.get('method')} {req.get('url')}")

        prompt = f"""Given these HTTP endpoints, perform deep injection point analysis:

{chr(10).join(summary)}

For EACH endpoint:
1. URL parameters, body parameters, headers that could be injectable
2. Parameter pollution opportunities
3. JSON/array field injection paths
4. Suggested payload types per injection point
5. Priority ranking (which to hit first)

Think about what's unique to the observed pattern — look for business logic and IDOR, not just SQLi/XSS."""
        return await self.run(prompt)
