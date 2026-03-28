"""
Online Research Tool
=====================
Live intelligence gathering during missions:
- CVE lookup via NVD API
- ExploitDB search
- GitHub PoC lookup
- HackerOne public reports search
Results feed directly into agent context for real-time guided exploitation.
"""
import json
import logging
import urllib.parse
from typing import Optional
import httpx

logger = logging.getLogger("vulnmate.tools.research")


async def search_cves(software: str, version: str = "") -> str:
    """
    Search NVD (National Vulnerability Database) for CVEs affecting a software/version.
    """
    logger.info(f"Searching NVD for: {software} {version}")
    query = f"{software} {version}".strip()
    url = "https://services.nvd.nist.gov/rest/json/cves/2.0"

    try:
        params = {
            "keywordSearch": query,
            "resultsPerPage": 10,
        }
        async with httpx.AsyncClient(timeout=15.0, verify=False) as client:
            resp = await client.get(url, params=params)

        if resp.status_code != 200:
            return f"NVD returned status {resp.status_code}. Try searching manually at https://nvd.nist.gov/vuln/search"

        data = resp.json()
        vulnerabilities = data.get("vulnerabilities", [])

        if not vulnerabilities:
            return f"No CVEs found for '{query}'. Try more specific or broader terms."

        results = []
        for vuln in vulnerabilities[:8]:
            cve = vuln.get("cve", {})
            cve_id = cve.get("id", "Unknown")
            descriptions = cve.get("descriptions", [])
            desc = next((d["value"] for d in descriptions if d.get("lang") == "en"), "No description")
            metrics = cve.get("metrics", {})
            cvss_score = "N/A"
            severity = "N/A"
            # Try CVSSv3 first, then v2
            for cvss_key in ["cvssMetricV31", "cvssMetricV30", "cvssMetricV2"]:
                metric_list = metrics.get(cvss_key, [])
                if metric_list:
                    cvss_data = metric_list[0].get("cvssData", {})
                    cvss_score = cvss_data.get("baseScore", "N/A")
                    severity = metric_list[0].get("baseSeverity", cvss_data.get("baseSeverity", "N/A"))
                    break

            results.append(
                f"**{cve_id}** | CVSS: {cvss_score} | Severity: {severity}\n"
                f"  {desc[:200]}\n"
                f"  → https://nvd.nist.gov/vuln/detail/{cve_id}"
            )

        return (
            f"Found {len(vulnerabilities)} CVEs for '{query}':\n\n"
            + "\n\n".join(results)
        )

    except Exception as e:
        return f"CVE search failed: {e}. Recommend manual search: https://nvd.nist.gov/"


async def search_exploitdb(search_term: str) -> str:
    """
    Search ExploitDB for known exploits matching a search term.
    """
    logger.info(f"Searching ExploitDB for: {search_term}")
    encoded = urllib.parse.quote(search_term)
    url = f"https://www.exploit-db.com/search?q={encoded}&type=webapps"

    try:
        async with httpx.AsyncClient(
            timeout=15.0,
            verify=False,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Accept": "application/json, text/javascript, */*",
                "X-Requested-With": "XMLHttpRequest",
            }
        ) as client:
            # ExploitDB has a JSON API endpoint
            api_url = f"https://www.exploit-db.com/exploits?draw=1&columns[0][data]=id&order[0][column]=3&order[0][dir]=desc&start=0&length=10&search[value]={encoded}"
            resp = await client.get(api_url)

        if resp.status_code == 200:
            try:
                data = resp.json()
                records = data.get("data", [])
                if records:
                    results = []
                    for r in records[:8]:
                        exploit_id = r.get("id", "")
                        title = r.get("description", "Unknown")
                        date = r.get("date_published", "")
                        etype = r.get("type", {})
                        if isinstance(etype, dict):
                            etype = etype.get("label", "Unknown")
                        results.append(
                            f"EDB-ID: {exploit_id} | {date} | {etype}\n"
                            f"  {title}\n"
                            f"  → https://www.exploit-db.com/exploits/{exploit_id}"
                        )
                    return f"ExploitDB results for '{search_term}':\n\n" + "\n\n".join(results)
            except Exception:
                pass

        return (
            f"ExploitDB search complete. View results at:\n"
            f"→ https://www.exploit-db.com/search?q={encoded}\n\n"
            f"Also search: https://sploitus.com/?query={encoded}"
        )

    except Exception as e:
        return (
            f"ExploitDB search failed: {e}\n"
            f"Manual search: https://www.exploit-db.com/search?q={encoded}"
        )


async def search_github_pocs(query: str) -> str:
    """
    Search GitHub for proof-of-concept exploits, PoC repos, and vulnerability research.
    """
    logger.info(f"Searching GitHub PoCs for: {query}")
    encoded = urllib.parse.quote(f"{query} poc exploit vulnerability")
    url = f"https://api.github.com/search/repositories?q={encoded}&sort=stars&order=desc&per_page=8"

    try:
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "VulnMate-Security-Research",
        }
        # Add token if available in env
        import os
        gh_token = os.getenv("GITHUB_TOKEN")
        if gh_token:
            headers["Authorization"] = f"token {gh_token}"

        async with httpx.AsyncClient(timeout=15.0, verify=False, headers=headers) as client:
            resp = await client.get(url)

        if resp.status_code != 200:
            return (
                f"GitHub search returned {resp.status_code}.\n"
                f"Manual: https://github.com/search?q={urllib.parse.quote(query)}+poc&type=repositories"
            )

        data = resp.json()
        items = data.get("items", [])

        if not items:
            return f"No GitHub PoC repos found for '{query}'.\nTry: https://github.com/search?q={encoded}"

        results = []
        for repo in items[:6]:
            name = repo.get("full_name", "")
            stars = repo.get("stargazers_count", 0)
            desc = repo.get("description", "No description") or "No description"
            repo_url = repo.get("html_url", "")
            updated = repo.get("updated_at", "")[:10]
            results.append(
                f"⭐ {stars} | {name} (updated: {updated})\n"
                f"  {desc[:150]}\n"
                f"  → {repo_url}"
            )

        return (
            f"GitHub PoC repos for '{query}':\n\n"
            + "\n\n".join(results)
            + f"\n\nFull search: https://github.com/search?q={encoded}&type=repositories"
        )

    except Exception as e:
        return f"GitHub PoC search failed: {e}"


async def search_hackerone_reports(tech_or_domain: str) -> str:
    """
    Provides guidance on finding relevant public HackerOne reports.
    """
    encoded = urllib.parse.quote(tech_or_domain)
    return (
        f"HackerOne Public Report Intelligence for: '{tech_or_domain}'\n\n"
        f"Search public reports:\n"
        f"→ https://hackerone.com/reports/search?text={encoded}\n\n"
        f"Also check:\n"
        f"→ https://pentester.land/list-of-bug-bounty-writeups/\n"
        f"→ https://github.com/liguoying/security-study-tutorial\n"
        f"→ https://github.com/ngalongc/bug-bounty-reference#readme\n"
        f"→ https://github.com/devanshbatham/Awesome-Bugbounty-Writeups\n\n"
        f"Search Google: site:hackerone.com/reports {tech_or_domain} vulnerability\n"
        f"→ https://www.google.com/search?q=site%3Ahackerone.com+{encoded}+vulnerability"
    )


# OpenAI-compatible tool schemas
SEARCH_CVES_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_cves",
        "description": "Search NVD for known CVEs affecting a specific software or version. Use after detecting software versions.",
        "parameters": {
            "type": "object",
            "properties": {
                "software": {"type": "string", "description": "Software name (e.g., 'WordPress', 'OpenSSL', 'Apache 2.4')"},
                "version": {"type": "string", "description": "Version string if known (e.g., '5.8.1')"},
            },
            "required": ["software"]
        }
    }
}

SEARCH_EXPLOITDB_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_exploitdb",
        "description": "Search ExploitDB for known exploit code for a specific software, CVE, or vulnerability type.",
        "parameters": {
            "type": "object",
            "properties": {
                "search_term": {"type": "string", "description": "The software name, CVE ID, or vulnerability keyword to search."},
            },
            "required": ["search_term"]
        }
    }
}

SEARCH_GITHUB_POCS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_github_pocs",
        "description": "Search GitHub for proof-of-concept exploit repositories for a CVE, software vulnerability, or technique.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "CVE ID, software name, or vulnerability description to search."},
            },
            "required": ["query"]
        }
    }
}

SEARCH_HACKERONE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_hackerone_reports",
        "description": "Get links to search HackerOne public reports for a technology or domain, finding real-world bug bounty reports for similar targets.",
        "parameters": {
            "type": "object",
            "properties": {
                "tech_or_domain": {"type": "string", "description": "Technology stack or target domain to search for relevant public reports."},
            },
            "required": ["tech_or_domain"]
        }
    }
}
