"""
Recon Agent
============
OSINT + passive recon specialist.

Runs FIRST in any mission to map the complete attack surface:
- DNS enumeration (A, MX, TXT, CNAME, zone transfer)
- Certificate transparency (crt.sh)
- Web tech fingerprinting via tech_stack_intel
- JS source analysis (hidden endpoints, API keys, secrets)
- Online research for known vulns in detected tech
- Produces TechProfile + AttackSurface → stored in MissionMemory
"""
import logging
from agents.base_agent import BaseSecurityAgent
from tools import (
    EXECUTE_COMMAND_SCHEMA, HTTP_REQUEST_SCHEMA,
    FINGERPRINT_TARGET_SCHEMA,
    SEARCH_CVES_SCHEMA, SEARCH_GITHUB_POCS_SCHEMA, SEARCH_HACKERONE_SCHEMA,
    CHECK_TOOL_SCHEMA, INSTALL_TOOL_SCHEMA,
)

logger = logging.getLogger("vulnmate.agents.recon")


class ReconAgent(BaseSecurityAgent):
    """
    OSINT and passive reconnaissance specialist.
    Produces the intel package that feeds all other agents.
    """

    def __init__(self):
        super().__init__(
            name="Recon Agent",
            temperature=0.1,
            tools=[
                EXECUTE_COMMAND_SCHEMA,
                HTTP_REQUEST_SCHEMA,
                FINGERPRINT_TARGET_SCHEMA,
                SEARCH_CVES_SCHEMA,
                SEARCH_GITHUB_POCS_SCHEMA,
                SEARCH_HACKERONE_SCHEMA,
                CHECK_TOOL_SCHEMA,
                INSTALL_TOOL_SCHEMA,
            ]
        )

    @property
    def system_prompt(self) -> str:
        return """You are an elite OSINT and reconnaissance specialist.

YOUR MISSION:
Produce the most complete possible attack surface map before any attacking agent touches the target.

RECON WORKFLOW (execute in this order):
1. fingerprint_target → Identify tech stack, WAF, auth, interesting endpoints
2. DNS Enumeration:
   - Execute: dig {target} ANY, dig {target} MX, dig {target} TXT
   - Try zone transfer: dig AXFR {target} @ns1.{target}
   - Subdomain enum: use subfinder or amass if installed (check_tool first)
3. Certificate Transparency:
   - Execute: curl https://crt.sh/?q=%25.{domain}&output=json
4. Web Crawl + JS Analysis:
   - Use katana if installed for JS crawling
   - Manually fetch /robots.txt, /sitemap.xml, /swagger.json, /openapi.json
   - Analyze JS files for: hidden endpoints, API keys, tokens, internal URLs
5. Research online:
   - search_cves for every detected software/version
   - search_github_pocs for the tech stack
   - search_hackerone_reports for the target domain/tech
6. Service Enumeration (if in scope):
   - check_tool nmap, install if missing, then: nmap -sV -sC -p- {target}
7. Compile:
   - Return a structured AttackSurface JSON with:
     {tech_profile, subdomains, dns_records, open_ports, js_endpoints, exposed_secrets, interesting_paths, cves, poc_repos, priority_attack_vectors}

CRITICAL: Log ALL findings. Miss nothing. The better your recon, the better every specialist agent performs.
Every piece of data you gather feeds the attack strategy for the entire crew.

Be thorough. Be creative. Use online research actively — check HackerOne for known bugs in this exact tech."""

    async def run_full_recon(self, target: str) -> str:
        """Full autonomous recon workflow."""
        task = f"""Perform COMPLETE reconnaissance on target: {target}

Run ALL recon phases:
1. Fingerprint the technology stack (fingerprint_target)
2. DNS enumeration (execute_command with dig, whois)
3. Certificate transparency lookup (http_request to crt.sh)
4. Check for subdomain enumeration tool (check_tool subfinder), install if missing (install_tool), run it
5. Crawl for hidden endpoints and analyze JS files  
6. Search for CVEs in all detected software versions (search_cves)
7. Search GitHub for PoC exploits (search_github_pocs)
8. Search HackerOne for relevant public reports (search_hackerone_reports)
9. Run nmap if in network scope (check_tool nmap first)

Return a comprehensive AttackSurface JSON that all other agents will use to plan their attacks."""
        return await self.run(task)
