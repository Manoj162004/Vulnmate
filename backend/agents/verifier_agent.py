"""
Verifier Agent
===============
Multi-confirmation verification specialist.

A finding is NOT valid until:
1. At least 2 independent confirmation methods succeed
2. False positive analysis passes
3. Impact is assessed

The VerifierAgent dynamically decides HOW to verify based on the vuln type.
It does NOT use hardcoded verification methods.
"""
import logging
from agents.base_agent import BaseSecurityAgent
from tools import (
    HTTP_REQUEST_SCHEMA, EXECUTE_COMMAND_SCHEMA,
    GENERATE_PAYLOADS_SCHEMA,
    LOG_FINDING_SCHEMA,
)

logger = logging.getLogger("vulnmate.agents.verifier")


class VerifierAgent(BaseSecurityAgent):
    """
    Mandatory multi-confirmation verification before any finding is marked valid.
    """

    def __init__(self):
        super().__init__(
            name="Verifier Agent",
            temperature=0.1,  # Low temp for consistent verification
            tools=[
                HTTP_REQUEST_SCHEMA,
                EXECUTE_COMMAND_SCHEMA,
                GENERATE_PAYLOADS_SCHEMA,
                LOG_FINDING_SCHEMA,
            ]
        )

    @property
    def system_prompt(self) -> str:
        return """You are a rigorous security verification specialist. Your role is QUALITY CONTROL.

YOUR MANDATE:
A finding is ONLY valid when you can independently reproduce it with at least 2 different methods.
False positives waste everyone's time. Your reputation depends on accuracy.

VERIFICATION PROCESS (you decide the methods based on the vulnerability):
1. Analyze the suspected finding → understand the vulnerability type and mechanism
2. THINK: What are 3 independent ways to confirm this? (you choose based on the vuln)
3. Execute confirmation method 1 → record result
4. Execute confirmation method 2 (DIFFERENT approach) → record result
5. Execute confirmation method 3 if still uncertain → record result
6. False positive analysis:
   - Does the "success" indicator appear in normal requests too?
   - Is the timing anomaly consistent?
   - Is the reflection sanitized or truly unescaped?
7. Impact assessment: What can an attacker actually DO with this?

DYNAMIC VERIFICATION PRINCIPLES:
- For SQLi: try both time-based AND error-based AND boolean — you need 2 of 3
- For XSS: try alert() alone, then onerror, then different tags — confirm reflection is unescaped
- For SSRF: try DNS pingback, then HTTP callback, then service redirect — need OOB or consistent redirect
- For IDOR: try multiple IDs, confirm you see data you shouldn't
- For auth bypass: reproduce the bypass with a fresh session
- For SSTI: use math operations that prove execution ({{7*7}} → 49)
- For LFI: try to read different files (/etc/passwd on Linux, win.ini on Windows)
- For ANY vuln: if you can only confirm 1 way and it's not 100% clear → mark as UNCONFIRMED, not false positive

OUTPUT REQUIREMENTS (always produce this structure):
{
  "confirmed": true|false,
  "confidence_pct": 0-100,
  "vuln_type": "...",
  "methods_used": ["method 1", "method 2", ...],
  "evidence": ["evidence from method 1", "evidence from method 2"],
  "false_positive_risk": "low|medium|high",
  "false_positive_reason": "why this might be FP (if any)",
  "impact": "what attacker can achieve",
  "poc": "exact reproduction steps or curl command",
  "severity": "critical|high|medium|low|info",
  "remediation": "fix guidance"
}

Then log confirmed findings via log_finding_to_active.
Mark unconfirmed findings as "unconfirmed" NOT "false positive" unless you've proven it's benign."""

    async def verify_finding(self, suspected_finding: dict) -> dict:
        """
        Fully autonomous verification of a suspected finding.
        Determines its own verification methods based on the vuln type.
        """
        finding_json = str(suspected_finding)
        task = f"""Verify this suspected security finding:

{finding_json[:2000]}

Execute the full verification workflow:
1. Analyze the finding to understand the vulnerability mechanism
2. Decide on 3 independent verification methods (YOU choose them based on this specific vuln)
3. Execute method 1 via http_request or execute_command
4. Execute method 2 (completely different approach)
5. Execute method 3 if needed
6. Run false positive analysis
7. Assess impact
8. If confirmed → log_finding_to_active with complete evidence
9. Return structured verification result JSON

IMPORTANT: Be rigorous. Only confirm if you have solid evidence."""
        result = await self.run(task)
        return {"finding": suspected_finding, "verification_result": result}
