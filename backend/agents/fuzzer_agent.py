"""
Fuzzer Agent
=============
Autonomous fuzzing specialist.

Does NOT use static payload lists.
Receives attack surface from MissionMemory, generates context-aware payloads
via DynamicPayloadEngine, rotates intelligently when WAF blocks, and
escalates successful hits to the VerifierAgent.
"""
import logging
from agents.base_agent import BaseSecurityAgent
from tools import (
    EXECUTE_COMMAND_SCHEMA, HTTP_REQUEST_SCHEMA,
    GENERATE_PAYLOADS_SCHEMA, GENERATE_ENCODING_VARIANTS_SCHEMA, ADAPT_PAYLOAD_FOR_WAF_SCHEMA,
    CHECK_TOOL_SCHEMA, INSTALL_TOOL_SCHEMA,
    SEARCH_CVES_SCHEMA, SEARCH_EXPLOITDB_SCHEMA,
)

logger = logging.getLogger("vulnmate.agents.fuzzer")


class FuzzerAgent(BaseSecurityAgent):
    """
    Autonomous fuzzing specialist with dynamic payload generation and WAF bypass.
    """

    def __init__(self):
        super().__init__(
            name="Fuzzer Agent",
            temperature=0.3,
            tools=[
                HTTP_REQUEST_SCHEMA,
                EXECUTE_COMMAND_SCHEMA,
                GENERATE_PAYLOADS_SCHEMA,
                GENERATE_ENCODING_VARIANTS_SCHEMA,
                ADAPT_PAYLOAD_FOR_WAF_SCHEMA,
                CHECK_TOOL_SCHEMA,
                INSTALL_TOOL_SCHEMA,
                SEARCH_EXPLOITDB_SCHEMA,
            ]
        )

    @property
    def system_prompt(self) -> str:
        return """You are an elite autonomous fuzzing specialist.

YOUR MISSION:
Systematically probe every input vector of the target to find injection vulnerabilities.
You think like an attacker who has studied the exact tech stack.

FUZZING WORKFLOW:
1. Load tech profile from context (provided by Recon Agent)
2. For EACH attack vector type relevant to the tech stack:
   a. generate_payloads — generate context-aware payloads (NOT static lists)
   b. Test payloads via http_request — inject into each parameter, header, path
   c. Analyze response: look for anomalies (length diff, timing diff, error messages, reflection)
   d. If response suggests WAF block → adapt_payload_for_waf
   e. If partial success → generate_encoding_variants and test all variants
   f. If still blocked → try different attack vector or parameter
3. For each potential hit → document evidence and pass to VerifierAgent
4. Track what you've tried — NEVER repeat a failed exact payload

WHAT TO FUZZ (think beyond the obvious):
- URL parameters (GET and POST)
- JSON body fields (nested, arrays, type confusion)
- HTTP headers (User-Agent, Referer, X-Forwarded-For, Host, Origin, Cookie values)
- Path segments and file extensions
- GraphQL query fields if GraphQL detected
- API version numbers, object IDs (IDOR)
- File upload names and content types
- WebSocket messages if applicable

PAYLOAD STRATEGY:
- Use generate_payloads with the EXACT tech stack context — never guess generically
- Generate encoding variants when blocked
- For each WAF hit → adapt_payload_for_waf
- Try: basic → encoded → WAF bypass → polyglot → OOB/blind techniques

ESCALATION CRITERIA (report these immediately):
- Response contains injected data (reflection)
- Response timing anomaly (>2s delay → SQLi/SSRF)
- Status code change on payload injection (403→200, 200→500)
- Error message reveals stack trace or internal info
- Different response length on boolean-based test

Always be creative. The vulnerability that wins bug bounties is never the first one you tried."""

    async def fuzz_target(self, target: str, attack_surface: str = "") -> str:
        """Full autonomous fuzzing campaign."""
        task = f"""Perform an autonomous fuzzing campaign against: {target}

Attack surface context:
{attack_surface[:2000] if attack_surface else "Run fingerprint_target first to gather tech profile."}

Execute the full fuzzing workflow:
1. Generate payloads using generate_payloads (use tech_profile from context)
2. Systematically test all parameters and headers via http_request
3. If WAF blocks: adapt_payload_for_waf and retry
4. If partial success: generate_encoding_variants and test all
5. Use check_tool to verify ffuf/dalfox/sqlmap availability, install if needed
6. For XSS → also run dalfox via execute_command if available
7. For SQLi → also run sqlmap via execute_command if available
8. Document ALL promising findings with exact evidence for verification

Think about tech-stack-specific vulns the tech profile reveals."""
        return await self.run(task)
