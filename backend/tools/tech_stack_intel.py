"""
Tech Stack Intelligence Tool
=============================
MUST run before any attack phase.
Fingerprints the target completely so all agents can tailor their strategies
to the specific tech stack, framework, and application behavior.
"""
import json
import logging
import re
from typing import Optional
import httpx

logger = logging.getLogger("vulnmate.tools.tech_stack")

# Known signatures for CMS/Framework detection
FRAMEWORK_SIGNATURES = {
    "WordPress": [
        r"wp-content", r"wp-includes", r"WordPress", r"wp-json",
    ],
    "Laravel": [
        r"laravel_session", r"X-Powered-By: PHP", r"Illuminate",
        r"Laravel\s", r"/vendor/", r"XSRF-TOKEN",
    ],
    "Django": [
        r"csrfmiddlewaretoken", r"Django", r"djdt", r"__django",
        r"wsgi.input",
    ],
    "Rails": [
        r"X-Runtime", r"_rails_session", r"Phusion Passenger",
        r"authenticity_token",
    ],
    "Spring Boot": [
        r"X-Application-Context", r"Whitelabel Error Page",
        r"/actuator", r"Spring Framework", r"JSESSIONID",
    ],
    "Express/Node.js": [
        r"X-Powered-By: Express", r"connect\.sid", r"node_modules",
    ],
    "ASP.NET": [
        r"ASP\.NET", r"__VIEWSTATE", r"X-Powered-By: ASP\.NET",
        r"\.aspx", r"__RequestVerificationToken",
    ],
    "Flask": [
        r"Werkzeug", r"flask_session", r"Flask", r"Jinja2",
    ],
    "GraphQL": [
        r"graphql", r"__schema", r"introspection",
    ],
    "Next.js": [
        r"__NEXT_DATA__", r"/_next/", r"next\.config",
    ],
    "Nginx": [r"Server: nginx"],
    "Apache": [r"Server: Apache"],
    "IIS": [r"Server: Microsoft-IIS", r"X-Powered-By: ASP\.NET"],
    "Cloudflare": [r"cf-ray", r"__cfduid", r"Cloudflare"],
}

WAF_SIGNATURES = {
    "Cloudflare": [r"cf-ray", r"cloudflare", r"__cfduid", r"Attention Required"],
    "ModSecurity": [r"mod_security", r"NOYB", r"406 Not Acceptable"],
    "Imperva/Incapsula": [r"visid_incap", r"incap_ses", r"X-Iinfo"],
    "Akamai": [r"AkamaiGHost", r"Akamai"],
    "F5 BIG-IP": [r"BigIP", r"F5", r"TS[a-zA-Z0-9]{8}="],
    "AWS WAF": [r"x-amzn-RequestId", r"aws-waf"],
    "Sucuri": [r"sucuri", r"x-sucuri"],
}

AUTH_SIGNATURES = {
    "JWT": [r"Bearer ", r"\.eyJ", r"Authorization: Bearer"],
    "Basic Auth": [r"Authorization: Basic", r"WWW-Authenticate: Basic"],
    "OAuth2": [r"access_token", r"oauth", r"Bearer token"],
    "Session Cookie": [r"session", r"PHPSESSID", r"JSESSIONID", r"connect\.sid"],
    "API Key": [r"api[-_]?key", r"x-api-key", r"apikey"],
}


async def fingerprint_target(url: str) -> str:
    """
    Perform comprehensive tech stack fingerprinting on a target URL.
    Returns a JSON TechProfile that feeds all agent attack strategies.
    """
    logger.info(f"Fingerprinting target: {url}")

    tech_profile = {
        "target": url,
        "frameworks": [],
        "server": "Unknown",
        "waf": None,
        "auth_mechanisms": [],
        "api_type": "unknown",
        "interesting_headers": {},
        "js_libraries": [],
        "endpoints_discovered": [],
        "attack_notes": [],
        "raw_headers": {},
    }

    try:
        async with httpx.AsyncClient(
            timeout=30.0,
            verify=False,
            follow_redirects=True
        ) as client:
            # Primary request
            response = await client.get(url, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })

            headers_str = str(dict(response.headers)).lower()
            body = response.text[:10000]
            combined = headers_str + " " + body.lower()

            tech_profile["raw_headers"] = dict(response.headers)
            tech_profile["status_code"] = response.status_code

            # Server detection
            server_header = response.headers.get("server", "")
            if server_header:
                tech_profile["server"] = server_header

            # Framework detection
            for fw, patterns in FRAMEWORK_SIGNATURES.items():
                for pat in patterns:
                    if re.search(pat, combined, re.IGNORECASE):
                        if fw not in tech_profile["frameworks"]:
                            tech_profile["frameworks"].append(fw)
                        break

            # WAF detection
            for waf_name, patterns in WAF_SIGNATURES.items():
                for pat in patterns:
                    if re.search(pat, combined, re.IGNORECASE):
                        tech_profile["waf"] = waf_name
                        break
                if tech_profile["waf"]:
                    break

            # Auth mechanism detection
            for auth_name, patterns in AUTH_SIGNATURES.items():
                for pat in patterns:
                    if re.search(pat, combined, re.IGNORECASE):
                        if auth_name not in tech_profile["auth_mechanisms"]:
                            tech_profile["auth_mechanisms"].append(auth_name)
                        break

            # API type
            content_type = response.headers.get("content-type", "")
            if "application/json" in content_type:
                tech_profile["api_type"] = "REST/JSON"
            elif "text/xml" in content_type or "application/xml" in content_type:
                tech_profile["api_type"] = "SOAP/XML"
            elif "graphql" in combined:
                tech_profile["api_type"] = "GraphQL"

            # Interesting security headers (or lack thereof)
            security_headers = [
                "x-frame-options", "x-content-type-options",
                "content-security-policy", "strict-transport-security",
                "x-xss-protection", "referrer-policy",
                "permissions-policy"
            ]
            for hdr in security_headers:
                val = response.headers.get(hdr)
                if val:
                    tech_profile["interesting_headers"][hdr] = val
                else:
                    tech_profile["attack_notes"].append(f"Missing security header: {hdr}")

            # JS library detection from body
            js_patterns = {
                "jQuery": r"jquery[.-](\d+\.\d+)",
                "React": r"react(?:\.min)?\.js|__reactFiber",
                "Angular": r"angular(?:\.min)?\.js|ng-version",
                "Vue.js": r"vue(?:\.min)?\.js|__vue__",
                "Bootstrap": r"bootstrap(?:\.min)?\.js",
                "Lodash": r"lodash(?:\.min)?\.js",
            }
            for lib, pat in js_patterns.items():
                if re.search(pat, body, re.IGNORECASE):
                    tech_profile["js_libraries"].append(lib)

            # Probe common endpoints
            common_probes = [
                ("/robots.txt", "robots/sitemap"),
                ("/sitemap.xml", "robots/sitemap"),
                ("/.git/HEAD", "CRITICAL: Git repo exposed"),
                ("/.env", "CRITICAL: .env file exposed"),
                ("/api", "API endpoint"),
                ("/graphql", "GraphQL endpoint"),
                ("/admin", "Admin panel"),
                ("/wp-admin", "WordPress admin"),
                ("/actuator", "Spring actuator"),
                ("/api/v1", "REST API v1"),
                ("/swagger.json", "API docs exposed"),
                ("/openapi.json", "API docs exposed"),
                ("/.well-known/security.txt", "security.txt"),
            ]

            for path, note in common_probes:
                try:
                    probe_url = url.rstrip("/") + path
                    probe = await client.get(probe_url, timeout=8.0)
                    if probe.status_code not in [404, 403, 429]:
                        tech_profile["endpoints_discovered"].append({
                            "path": path,
                            "status": probe.status_code,
                            "note": note,
                        })
                        if "CRITICAL" in note:
                            tech_profile["attack_notes"].append(f"⚠️ {note}: {path}")
                except Exception:
                    pass

    except Exception as e:
        logger.error(f"Fingerprinting failed: {e}")
        tech_profile["error"] = str(e)

    result = json.dumps(tech_profile, indent=2)
    logger.info(f"Fingerprint complete: {tech_profile['frameworks']}, WAF: {tech_profile['waf']}, "
                f"Auth: {tech_profile['auth_mechanisms']}")
    return result


FINGERPRINT_TARGET_SCHEMA = {
    "type": "function",
    "function": {
        "name": "fingerprint_target",
        "description": "Fingerprint a target URL to identify tech stack, WAF, auth mechanisms, and interesting endpoints. Run this FIRST before any attacks.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "The target URL to fingerprint."
                }
            },
            "required": ["url"]
        }
    }
}
