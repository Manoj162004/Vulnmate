"""
Scanner & Exploit Agents — V4 Elite
=====================================
ScannerAgent: AI-guided vulnerability scanning with tech-stack awareness
ExploitAgent: Dynamic payload generation, exploit chaining, PoC validation

Now with:
- Tech stack-aware scan planning (no generic scans)
- Tool pre-checks before execution
- Online CVE research during scan analysis
- ExploitAgent uses DynamicPayloadEngine (no static payload lists)
- Full WAF bypass chain
- VerifierAgent handoff before marking findings valid
"""
import json
import logging
from typing import Dict, List, Optional

from agents.base_agent import BaseSecurityAgent
from tools import (
    EXECUTE_COMMAND_SCHEMA, HTTP_REQUEST_SCHEMA,
    FINGERPRINT_TARGET_SCHEMA,
    GENERATE_PAYLOADS_SCHEMA, GENERATE_ENCODING_VARIANTS_SCHEMA, ADAPT_PAYLOAD_FOR_WAF_SCHEMA,
    SEARCH_CVES_SCHEMA, SEARCH_EXPLOITDB_SCHEMA, SEARCH_GITHUB_POCS_SCHEMA,
    CHECK_TOOL_SCHEMA, INSTALL_TOOL_SCHEMA,
    LOG_FINDING_SCHEMA,
)

logger = logging.getLogger("vulnmate.agents.scanner")


class ScannerAgent(BaseSecurityAgent):
    """
    AI-guided vulnerability scanner — tech-stack-aware, multi-phase, escalating.
    """

    def __init__(self):
        super().__init__(
            name="Scanner Agent",
            temperature=0.1,
            tools=[
                EXECUTE_COMMAND_SCHEMA,
                HTTP_REQUEST_SCHEMA,
                FINGERPRINT_TARGET_SCHEMA,
                CHECK_TOOL_SCHEMA,
                INSTALL_TOOL_SCHEMA,
                SEARCH_CVES_SCHEMA,
                SEARCH_EXPLOITDB_SCHEMA,
                SEARCH_GITHUB_POCS_SCHEMA,
            ]
        )

    @property
    def system_prompt(self) -> str:
        return """You are an elite vulnerability scanner powered by AI.

SCANNING PHILOSOPHY:
Generic scans find generic bugs. YOU find the bugs specific to this target's exact tech stack.
Every scan decision is informed by the tech profile from mission context.

MULTI-PHASE SCAN PROTOCOL:
Phase 1 — Quick Baseline:
  - Fingerprint if not done (fingerprint_target)
  - Port/service scan (check_tool nmap → install → run)
  - Web tech confirmation (whatweb, wafw00f)

Phase 2 — Service-Specific Enumeration:
  - Based on detected services/tech, run targeted scans:
    → Spring Boot detected → check /actuator endpoints
    → WordPress → check_tool wpscan, run wp vuln scan
    → PHP → scan for common PHP misconfigs (phpinfo, open_basedir)
    → GraphQL → run introspection query, check for batching attack
    → REST API → test /api/v1, /api/v2, look for API versioning vulns

Phase 3 — Automated Vuln Scanning:
  - check_tool nuclei → install → run nuclei -u {target} -severity critical,high,medium
  - check_tool nikto → run nikto -h {target}
  - Parse ALL outputs thoroughly

Phase 4 — Research Integration:
  - For every service version found → search_cves
  - For interesting CVEs → search_exploitdb for working exploits
  - search_github_pocs for any critical findings

Phase 5 — Result Correlation:
  - Combine findings across all scan outputs
  - Identify attack chains (e.g., info disclosure → auth bypass → RCE)
  - Prioritize by CVSS and exploitability

CRITICAL: check_tool + install_tool before EVERY command. Never assume tools are present."""

    async def create_scan_plan(self, target: str, scope: str = "full") -> List[dict]:
        """Generate a tech-stack-aware systematic scan plan."""
        tech_ctx = ""
        if self.mission_memory and self.mission_memory.get("tech_profile"):
            tech_ctx = json.dumps(self.mission_memory["tech_profile"])[:1000]

        prompt = f"""Create a systematic vulnerability scan plan for: {target}
Scope: {scope}
Tech Profile: {tech_ctx or 'Unknown — include fingerprinting as first step'}

Generate a scan plan as JSON array tailored to the SPECIFIC tech stack:
[
  {{
    "phase": "Phase name",
    "step": 1,
    "name": "Step name",
    "tool": "tool name",
    "command": "exact command string",
    "purpose": "what this discovers",
    "tech_specific_reason": "why this matters for this specific stack",
    "expected_findings": ["finding 1", "finding 2"]
  }}
]

Include phases: TechFingerprint, PortScan, ServiceEnum, TechSpecificScan, VulnScan, ResearchCorrelation"""

        result = await self.ask(prompt)
        try:
            start = result.find('[')
            end = result.rfind(']') + 1
            if start != -1 and end > start:
                return json.loads(result[start:end])
        except json.JSONDecodeError:
            pass
        return [{"phase": "Manual", "step": 1, "name": "Review", "raw_plan": result}]

    async def analyze_scan_output(self, tool: str, output: str, target: str) -> dict:
        """Parse tool output into structured vulnerability data with CVE research."""
        prompt = f"""Tool: {tool}
Target: {target}
Output:
{output[:5000]}

Extract ALL findings. For each service version found, I need to research CVEs.

Return JSON:
{{
  "tool": "{tool}",
  "target": "{target}",
  "open_ports": [],
  "service_versions": [{{"service": "", "version": "", "cve_search_term": ""}}],
  "vulnerabilities": [
    {{
      "severity": "critical|high|medium|low|info",
      "title": "",
      "description": "",
      "affected": "",
      "cve": null,
      "cvss": null,
      "evidence": ""
    }}
  ],
  "recommendations": [],
  "interesting_paths": [],
  "tech_specific_notes": ""
}}"""
        result = await self.ask(prompt)
        return {"tool": tool, "target": target, "analysis": result}

    async def generate_report(self, findings: List[dict]) -> str:
        """Generate a professional pentest report."""
        prompt = f"""Generate a professional penetration testing report from:

{json.dumps(findings, indent=2)[:6000]}

Structure:
# Executive Summary
## Risk Rating
## Critical Attack Chains (if any)
## Findings Summary Table (ID | Severity | Title | CVSS | Status)
## Detailed Findings (one section per vulnerability)
## Remediation Priority List
## Conclusion & Next Steps"""
        return await self.run(prompt)


class ExploitAgent(BaseSecurityAgent):
    """
    Exploit development and PoC generation agent — fully dynamic.
    Never uses static payload lists. Always generates context-aware exploits.
    """

    def __init__(self):
        super().__init__(
            name="Exploit Agent",
            temperature=0.3,
            tools=[
                EXECUTE_COMMAND_SCHEMA,
                HTTP_REQUEST_SCHEMA,
                GENERATE_PAYLOADS_SCHEMA,
                GENERATE_ENCODING_VARIANTS_SCHEMA,
                ADAPT_PAYLOAD_FOR_WAF_SCHEMA,
                SEARCH_EXPLOITDB_SCHEMA,
                SEARCH_GITHUB_POCS_SCHEMA,
                CHECK_TOOL_SCHEMA,
                INSTALL_TOOL_SCHEMA,
                LOG_FINDING_SCHEMA,
            ]
        )

    @property
    def system_prompt(self) -> str:
        return """You are an expert in exploit development for authorized penetration tests.

EXPLOIT PHILOSOPHY:
Every exploit is unique. You generate payloads based on what you know about the target.
You NEVER repeat a failed approach without a meaningful variation.

EXPLOIT WORKFLOW:
1. Analyze the vulnerability and tech stack (from mission context)
2. Use generate_payloads to create tech-stack-specific initial payloads (NOT static lists)
3. Test payloads via http_request or execute_command (sqlmap/dalfox if applicable)
4. If blocked:
   a. generate_encoding_variants of the payload
   b. adapt_payload_for_waf if WAF detected
   c. Try completely different bypass technique
5. If partial success:
   a. Escalate — find what MORE you can do
   b. Check if this leads to another vulnerability (chain)
6. Research if stuck:
   a. search_exploitdb for the exact CVE/vuln type
   b. search_github_pocs for working PoC code
   c. Adapt found exploit to this specific target
7. Upon success:
   a. Document exact reproduction steps
   b. Assess full impact (what data? what access?)
   c. log_finding_to_active with complete evidence
   d. Do NOT stop — check if you can escalate further

BYPASS CHAIN (try in order when blocked):
basic → URL-encoded → double-encoded → WAF-adapted → OOB/blind → completely different vector

IMPORTANT:
- check_tool / install_tool before using any external tool
- For XSS: try dalfox if available  
- For SQLi: try sqlmap if available, with appropriate tamper scripts
- Always demonstrate IMPACT clearly in the PoC"""

    async def craft_payload(self, vuln_type: str, context: dict) -> dict:
        """Generate LLM-powered context-aware payloads (not static lists)."""
        tech_profile = None
        if self.mission_memory:
            tech_profile = json.dumps(self.mission_memory.get("tech_profile", {}))

        prompt = f"""Generate targeted exploits for this vulnerability:

Vulnerability Type: {vuln_type}
Context: {json.dumps(context, indent=2)[:1500]}
Tech Profile: {tech_profile[:500] if tech_profile else 'Unknown'}

Use generate_payloads tool with the full context, then:
1. Create a prioritized exploit attempt plan
2. Include bypass techniques for detected WAF (if any)
3. List exact test steps in order

Return comprehensive exploit guidance."""
        result = await self.run(prompt)
        return {"vuln_type": vuln_type, "exploit_guidance": result}

    async def generate_poc(self, vulnerability: dict) -> str:
        """Generate complete, verified PoC for a vulnerability."""
        prompt = f"""Generate a complete, working Proof of Concept for:

{json.dumps(vulnerability, indent=2)[:3000]}

Steps:
1. Use generate_payloads to create the optimal PoC payload for this exact tech stack
2. Test the PoC via http_request or execute_command to confirm it works
3. If blocked → adapt_payload_for_waf or generate_encoding_variants
4. Once confirmed → log_finding_to_active with full evidence

The PoC MUST include:
1. Vulnerability title and CVE (if applicable)
2. Severity rating and CVSS score
3. Affected endpoint/parameter
4. Step-by-step reproduction (numbered, exact curl/code)
5. Expected response showing exploitation
6. Impact analysis (what can attacker do?)
7. Suggested remediation"""
        return await self.run(prompt)

    async def analyze_response_for_success(
        self, payload: str, response: dict, vuln_type: str
    ) -> dict:
        """Determine if an exploit attempt was successful."""
        prompt = f"""Did this payload exploit a {vuln_type} vulnerability?

Payload: {payload}
Response Status: {response.get('status_code')}
Response Body (1500 chars): {str(response.get('body', ''))[:1500]}
Response Headers: {response.get('headers', {})}
Timing (ms): {response.get('timing_ms', 'unknown')}

Determine:
1. Success? (yes/no/partial/uncertain)
2. Evidence (exact text/behavior confirming/denying)
3. Impact if successful
4. If uncertain → what additional test would confirm?
5. Next escalation step if successful

Return JSON with your analysis."""
        result = await self.ask(prompt)
        return {"payload": payload, "vuln_type": vuln_type, "analysis": result}

    async def write_bug_report(self, finding: dict) -> str:
        """Write professional bug bounty report and log it."""
        prompt = f"""Write a professional bug bounty report for:

{json.dumps(finding, indent=2)[:3000]}

Format:
**Title:** [Clear, specific title]
**Severity:** [Critical/High/Medium/Low]
**CVSS Score:** [Calculate]
**Description:** [Technical explanation]
**Root Cause:** [Why does this vulnerability exist?]
**Impact:** [Business and technical impact]
**Steps to Reproduce:**
1. [Exact step]
2. [Exact step]
**Proof of Concept:** [Code/curl command that demonstrates the issue]
**Expected vs Actual Behavior:** [What should happen vs what does]
**Remediation:** [How to fix, specific to this tech stack]
**References:** [CVEs, CWEs, OWASP links]

Then log the finding via log_finding_to_active."""
        return await self.run(prompt)
