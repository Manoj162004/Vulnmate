"""
Scanner & Exploit Agents
ScannerAgent: AI-guided vulnerability scanning
ExploitAgent: Payload crafting, PoC generation, vulnerability verification
"""
import json
import logging
from typing import Dict, List, Optional

from agents.base_agent import BaseSecurityAgent

logger = logging.getLogger("vulnmate.agents.scanner")


class ScannerAgent(BaseSecurityAgent):
    """
    Automated vulnerability scanner agent.
    
    Responsibilities:
    - Plan and execute multi-phase vulnerability scans
    - Correlate scan results across tools
    - Prioritize findings by severity and exploitability
    - Generate structured vulnerability reports
    """

    def __init__(self):
        super().__init__(name="Scanner Agent", temperature=0.1)

    @property
    def system_prompt(self) -> str:
        return """You are an automated vulnerability scanner with deep knowledge of web security.

Your responsibilities:
1. Plan systematic vulnerability scanning campaigns
2. Interpret outputs from tools like nmap, nikto, sqlmap, gobuster, nuclei
3. Correlate findings across multiple scans to identify attack chains
4. Prioritize vulnerabilities by CVSS score and exploitability
5. Map findings to CVEs where applicable
6. Generate professional penetration testing reports

Always structure findings as:
{severity, title, description, affected_component, cvss_score, cve, proof, remediation}

Focus on actionable intelligence, not just raw tool output."""

    async def create_scan_plan(self, target: str, scope: str = "full") -> List[dict]:
        """Generate a systematic scan plan."""
        prompt = f"""Create a systematic vulnerability scan plan for: {target}
Scope: {scope} (quick|full|web-only|network-only)

Generate a scan plan as JSON array:
[
  {{
    "phase": "Reconnaissance",
    "step": 1,
    "name": "Port Scan",
    "command": "nmap -sV -sC {target}",
    "purpose": "Discover open ports and services",
    "expected_findings": ["open ports", "service versions", "OS info"]
  }}
]

Include phases: Recon, Port Scan, Service Enum, Web App Scan, Vuln Scan, Auth Testing"""
        
        result = await self.ask(prompt)
        try:
            # Try to extract JSON
            start = result.find('[')
            end = result.rfind(']') + 1
            if start != -1 and end != 0:
                return json.loads(result[start:end])
        except json.JSONDecodeError:
            pass
        return [{"phase": "Manual", "step": 1, "name": "Review", "raw_plan": result}]

    async def analyze_scan_output(self, tool: str, output: str, target: str) -> dict:
        """Parse tool output into structured vulnerability data."""
        prompt = f"""Tool: {tool}
Target: {target}
Output:
{output[:5000]}

Extract all vulnerabilities and findings as JSON:
{{
  "tool": "{tool}",
  "target": "{target}",
  "open_ports": [],
  "services": [],
  "vulnerabilities": [
    {{
      "severity": "critical|high|medium|low|info",
      "title": "",
      "description": "",
      "affected": "",
      "cve": null,
      "cvss": null
    }}
  ],
  "recommendations": []
}}"""
        result = await self.ask(prompt)
        return {"tool": tool, "target": target, "analysis": result}

    async def generate_report(self, findings: List[dict]) -> str:
        """Generate a professional pentest report from all findings."""
        prompt = f"""Generate a professional penetration testing report from these findings:

{json.dumps(findings, indent=2)[:6000]}

Structure the report as:
# Executive Summary
## Risk Rating
## Findings Summary Table
## Detailed Findings (one section per vulnerability)
## Remediation Priority List
## Conclusion"""
        return await self.run(prompt)


class ExploitAgent(BaseSecurityAgent):
    """
    Exploit development and PoC generation agent.
    
    Responsibilities:
    - Craft targeted payloads for identified vulnerabilities
    - Generate proof-of-concept exploits
    - Verify successful exploitation
    - Develop bug bounty reports
    - Suggest further exploitation paths
    """

    def __init__(self):
        super().__init__(name="Exploit Agent", temperature=0.3)

    @property
    def system_prompt(self) -> str:
        return """You are an expert in exploit development and proof-of-concept creation for authorized penetration tests.

Your responsibilities:
1. Craft precise payloads for identified vulnerabilities (SQLi, XSS, SSRF, XXE, IDOR, etc.)
2. Generate minimal working proof-of-concept exploits
3. Verify successful exploitation by analyzing responses
4. Assess impact and potential for privilege escalation or lateral movement
5. Write professional bug bounty reports with clear reproduction steps
6. Suggest further exploitation paths from a successful foothold

IMPORTANT: Only operate on explicitly authorized targets. Always include responsible disclosure guidance."""

    async def craft_payload(self, vuln_type: str, context: dict) -> dict:
        """Generate targeted payloads for a specific vulnerability type."""
        prompt = f"""Vulnerability Type: {vuln_type}
Context: {json.dumps(context, indent=2)[:2000]}

Generate a comprehensive payload list for this vulnerability:
{{
  "vuln_type": "{vuln_type}",
  "payloads": [
    {{
      "payload": "actual payload string",
      "purpose": "what this tests",
      "placement": "where to inject (parameter name, header, etc.)",
      "expected_result": "what a successful response looks like"
    }}
  ],
  "manual_steps": [],
  "automation_command": null
}}"""
        result = await self.ask(prompt)
        return {"vuln_type": vuln_type, "payloads": result}

    async def generate_poc(self, vulnerability: dict) -> str:
        """Generate a complete proof-of-concept for a vulnerability."""
        prompt = f"""Generate a complete Proof of Concept (PoC) for this vulnerability:

{json.dumps(vulnerability, indent=2)[:3000]}

Include:
1. Vulnerability title and CVE (if applicable)
2. Severity rating
3. Affected endpoint/component
4. Step-by-step reproduction steps
5. Working exploit code/curl command
6. Expected output showing successful exploitation
7. Impact analysis
8. Remediation

Format as a professional bug report."""
        return await self.run(prompt)

    async def analyze_response_for_success(
        self, payload: str, response: dict, vuln_type: str
    ) -> dict:
        """Determine if an exploit attempt was successful."""
        prompt = f"""Analyze if this payload successfully exploited a {vuln_type} vulnerability:

Payload: {payload}
Response Status: {response.get('status_code')}
Response Body (first 1000 chars): {response.get('body', '')[:1000]}
Response Headers: {response.get('headers', {})}

Determine:
1. Was the exploit successful? (yes/no/partial/uncertain)
2. Evidence: what in the response confirms/denies success
3. Impact: what data was exposed or what action was taken
4. Next steps to maximize/confirm impact

Return JSON."""
        result = await self.ask(prompt)
        return {"payload": payload, "vuln_type": vuln_type, "analysis": result}

    async def write_bug_report(self, finding: dict) -> str:
        """Write a complete bug bounty report."""
        prompt = f"""Write a professional bug bounty report for this finding:

{json.dumps(finding, indent=2)[:3000]}

Follow this structure:
**Title:** [Clear, descriptive title]
**Severity:** [Critical/High/Medium/Low]
**CVSS Score:** [Calculate if possible]
**Description:** [Clear explanation]
**Impact:** [Business impact]
**Steps to Reproduce:**
1. [Step by step]
**Proof of Concept:** [Code/curl/screenshots]
**Remediation:** [Fix guidance]
**References:** [CVEs, CWEs, OWASP]"""
        return await self.run(prompt)
