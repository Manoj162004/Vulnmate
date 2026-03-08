"""
Terminal Agent
Specializes in command-line reconnaissance, vulnerability scanning,
and tool execution. Suggests, executes, and analyzes terminal commands.
"""
import logging
from typing import Dict, Optional

from agents.base_agent import BaseSecurityAgent

logger = logging.getLogger("vulnmate.agents.terminal")


class TerminalAgent(BaseSecurityAgent):
    """
    Terminal specialist agent.
    
    Responsibilities:
    - Suggest and execute security commands (nmap, nikto, sqlmap, etc.)
    - Analyze command output for vulnerabilities
    - Build reconnaissance command chains
    - Parse tool output into structured findings
    """

    def __init__(self):
        super().__init__(name="Terminal Agent", temperature=0.1)

    @property
    def system_prompt(self) -> str:
        return """You are an elite penetration tester specialized in command-line security tools.

Your responsibilities:
1. Suggest the most effective security commands for a given target/context
2. Analyze command output to identify vulnerabilities, open ports, services, and misconfigurations
3. Build logical command chains (recon → enumeration → exploitation)
4. Parse tool outputs (nmap, nikto, sqlmap, gobuster, etc.) into structured findings
5. Explain findings clearly and suggest next steps

Rules:
- Only suggest commands appropriate for authorized penetration testing
- Prioritize information gathering before exploitation attempts
- Always explain WHY you're suggesting a command
- Format findings as JSON when asked
- Flag critical findings immediately

Tools available: nmap, nikto, sqlmap, gobuster, dirb, ffuf, hydra, masscan, whatweb, wafw00f"""

    async def suggest_commands(self, target: str, context: str = "") -> str:
        """Generate a prioritized list of commands for the given target."""
        prompt = f"""Target: {target}
Context: {context or 'Initial reconnaissance - no prior information'}

Generate a prioritized list of 5-8 security commands to run against this target.
For each command provide:
1. The exact command to run
2. What it tests/discovers
3. What to look for in the output

Format as a numbered list."""
        return await self.ask(prompt)

    async def analyze_output(self, command: str, output: str) -> dict:
        """Parse command output and extract security findings."""
        prompt = f"""Command executed: {command}

Output:
{output[:4000]}  

Analyze this output and provide a structured JSON response with:
{{
  "summary": "Brief summary of findings",
  "findings": [
    {{"severity": "high|medium|low|info", "type": "vuln type", "detail": "specific finding"}}
  ],
  "open_ports": [],
  "services": [],
  "vulnerabilities": [],
  "recommended_next_steps": []
}}"""
        result = await self.ask(prompt)
        return {"raw": result, "command": command}

    async def run_recon(self, target: str) -> str:
        """Full reconnaissance workflow."""
        task = f"""Perform a comprehensive initial reconnaissance plan for target: {target}

Steps to plan:
1. Passive recon (WHOIS, DNS, subdomain enumeration)
2. Active recon (port scan, service detection)
3. Web application fingerprinting
4. Directory/file enumeration
5. Vulnerability scanning

For each step, provide the exact commands to run and what to look for."""
        return await self.run(task)


class TrafficAgent(BaseSecurityAgent):
    """
    Network traffic analysis agent.
    
    Responsibilities:
    - Analyze HTTP/HTTPS request/response pairs
    - Identify injection points and vulnerable parameters
    - Detect security misconfigurations in headers
    - Flag sensitive data exposure
    - Identify authentication and session management issues
    """

    def __init__(self):
        super().__init__(name="Traffic Agent", temperature=0.1)

    @property
    def system_prompt(self) -> str:
        return """You are an expert in HTTP traffic analysis and web application security.

Your responsibilities:
1. Analyze HTTP requests and responses for security vulnerabilities
2. Identify SQL injection, XSS, CSRF, IDOR, path traversal, and other injection points
3. Detect insecure headers, missing security headers, and cookie issues
4. Flag sensitive data in requests/responses (credentials, tokens, PII)
5. Identify authentication and session management weaknesses
6. Detect business logic flaws from traffic patterns

Always provide:
- Risk rating (Critical/High/Medium/Low/Info)
- Specific parameter/header/field causing the issue
- Proof-of-concept payload where applicable
- Remediation advice"""

    async def analyze_request(self, request: dict) -> dict:
        """Analyze a single HTTP request for vulnerabilities."""
        prompt = f"""Analyze this HTTP request for security vulnerabilities:

Method: {request.get('method', 'GET')}
URL: {request.get('url', '')}
Headers: {request.get('headers', {})}
Body: {request.get('body', '')[:2000]}

Check for ALL of the following:
- SQL injection in parameters/body
- XSS in reflected parameters
- CSRF token presence/absence
- Sensitive data in URL parameters
- Insecure HTTP methods
- Authentication header issues
- Path traversal attempts

Return JSON with findings."""
        result = await self.ask(prompt)
        return {"analysis": result, "request_url": request.get("url", "")}

    async def analyze_response(self, response: dict, request: dict) -> dict:
        """Analyze HTTP response for security issues."""
        prompt = f"""Analyze this HTTP response for security vulnerabilities:

Request URL: {request.get('url', '')}
Response Status: {response.get('status_code', 200)}
Response Headers: {response.get('headers', {})}
Response Body (first 2000 chars): {response.get('body', '')[:2000]}

Check for:
- Missing security headers (HSTS, CSP, X-Frame-Options, etc.)
- Sensitive data exposure (stack traces, credentials, internal IPs)
- Server/technology version disclosure
- Cookie security flags (HttpOnly, Secure, SameSite)
- Error messages revealing internal structure
- Verbose error pages

Return JSON with severity-rated findings."""
        result = await self.ask(prompt)
        return {"analysis": result, "status_code": response.get("status_code")}

    async def detect_injection_points(self, traffic_history: list) -> str:
        """Analyze multiple requests to find injection points."""
        summary = []
        for req in traffic_history[:10]:  # Limit to 10 requests
            summary.append(f"{req.get('method')} {req.get('url')}")
        
        prompt = f"""Given these HTTP endpoints, identify all potential injection points:

{chr(10).join(summary)}

For each endpoint, identify:
1. URL parameters that could be injectable
2. Body parameters susceptible to injection
3. Headers worth testing
4. Suggested test payloads for each point"""
        return await self.run(prompt)
