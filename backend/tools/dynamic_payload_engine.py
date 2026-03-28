"""
Dynamic Payload Engine
=======================
NO hardcoded payload lists.
The LLM generates context-aware payloads based on:
- Detected tech stack (from TechStackIntel)
- Specific endpoint behavior  
- WAF fingerprint (if detected)
- Prior attempt results

Also handles encoding variations and WAF bypass mutations.
"""
import json
import logging
import os
from typing import Optional, List
from openai import AsyncOpenAI

logger = logging.getLogger("vulnmate.tools.payload_engine")


def _get_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=os.getenv("OPENAI_API_KEY", ""),
        base_url=os.getenv("OPENAI_BASE_URL") or None,
        timeout=60.0,
    )


async def generate_payloads(
    vuln_type: str,
    tech_profile: Optional[str] = None,
    context: Optional[str] = None,
    count: int = 15,
) -> str:
    """
    LLM-generated context-aware payloads.
    NOT a static list — tailored to the exact tech stack and vulnerability context.
    """
    logger.info(f"Generating {count} payloads for: {vuln_type}")

    tech_info = tech_profile or "Unknown tech stack — generate generic payloads with broad coverage"
    ctx_info = context or "No specific context"

    prompt = f"""You are an elite penetration tester generating targeted attack payloads.

VULNERABILITY TYPE: {vuln_type}

TECH PROFILE:
{tech_info[:1500]}

ADDITIONAL CONTEXT:
{ctx_info[:500]}

Generate exactly {count} SPECIFIC, TAILORED payloads for this exact vulnerability type and tech stack.

Rules:
1. Consider the specific framework/language for syntax (e.g., Jinja2 for Flask/Django SSTI, EL for Spring, ERB for Rails)
2. Include encoding variations where relevant (URL-encoded, base64, unicode, double-encoding)
3. Include WAF bypass variants if WAF is detected in tech profile
4. Progress from basic → advanced → polyglot/bypass payloads
5. For each payload, note WHERE to inject (parameter name, header, path segment, body field)
6. Think about what's UNIQUE to this tech stack that other scanners miss
7. Include out-of-band (OOB) variants where applicable (DNS callback, timing attacks)

Return ONLY a JSON array — no preamble, no explanation outside the JSON:
[
  {{
    "payload": "the exact payload string",
    "encoding": "none|url|double-url|base64|unicode|html-entity",
    "placement": "where to inject (e.g., 'parameter: id', 'header: X-Forwarded-For', 'path segment')",
    "purpose": "what this specific payload tests",
    "expected_success_indicator": "what response/behavior indicates success",
    "bypass_technique": "none or WAF bypass method used"
  }}
]"""

    client = _get_client()
    try:
        response = await client.chat.completions.create(
            model=os.getenv("DEFAULT_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": "You are an expert penetration tester specializing in targeted payload generation. You generate precise, stack-specific payloads, not generic lists."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.4,
        )
        content = response.choices[0].message.content or "[]"
        # Strip markdown code blocks if present
        content = content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        if content.endswith("```"):
            content = content[:-3]
        return content.strip()
    except Exception as e:
        logger.error(f"Payload generation failed: {e}")
        return json.dumps([{
            "payload": f"PAYLOAD_GEN_ERROR: {e}",
            "encoding": "none",
            "placement": "unknown",
            "purpose": "generation failed — try manual approach",
            "expected_success_indicator": "n/a",
            "bypass_technique": "none"
        }])


async def generate_encoding_variants(payload: str, methods: Optional[str] = None) -> str:
    """
    Generate multiple encoding variations of a given payload for WAF bypass.
    """
    import urllib.parse
    import base64
    import html

    variants = {"original": payload}

    # URL encoding
    variants["url_encoded"] = urllib.parse.quote(payload, safe="")
    # Double URL encoding
    variants["double_url_encoded"] = urllib.parse.quote(urllib.parse.quote(payload, safe=""), safe="")
    # HTML entity encoding
    variants["html_entity"] = html.escape(payload)
    # Base64
    variants["base64"] = base64.b64encode(payload.encode()).decode()
    # Unicode escape for JS contexts
    unicode_encoded = ""
    for ch in payload:
        if ord(ch) > 127 or ch in "<>\"'&;=":
            unicode_encoded += f"\\u{ord(ch):04x}"
        else:
            unicode_encoded += ch
    variants["unicode_escape"] = unicode_encoded
    # Hex encoding
    hex_encoded = "".join(f"%{byte:02x}" for byte in payload.encode())
    variants["hex_encoded"] = hex_encoded
    # Mixed case (for case-insensitive filters)
    mixed = ""
    for i, ch in enumerate(payload):
        if ch.isalpha():
            mixed += ch.upper() if i % 2 == 0 else ch.lower()
        else:
            mixed += ch
    variants["mixed_case"] = mixed
    # Null byte injection
    variants["null_byte"] = payload + "%00"
    # Comment injection (SQL/HTML)
    if "select" in payload.lower() or "union" in payload.lower():
        variants["sql_comment_bypass"] = payload.replace(" ", "/**/")
        variants["sql_inline_comment"] = payload.replace("SELECT", "SE/**/LECT").replace("UNION", "UN/**/ION")

    return json.dumps(variants, indent=2)


async def adapt_payload_for_waf(payload: str, waf_name: str, context: str = "") -> str:
    """
    Mutate a payload to bypass a specific WAF signature.
    Uses LLM to generate targeted bypass techniques.
    """
    logger.info(f"Adapting payload for WAF bypass: {waf_name}")

    prompt = f"""You are a WAF bypass specialist.

ORIGINAL PAYLOAD: {payload}
WAF DETECTED: {waf_name}
CONTEXT: {context or 'Web application injection point'}

Generate 5 WAF bypass variants of this payload specifically targeting {waf_name}'s known weaknesses.

Known WAF bypass techniques to consider:
- Case variation, comment insertion, whitespace manipulation
- Encoding chains (URL → base64 → hex)
- Null byte injection, HPP (HTTP Parameter Pollution)
- Chunked encoding, HTTP verb tampering
- Double encoding, Unicode normalization attacks
- Request body splitting, boundary manipulation for multipart
- Non-standard HTTP headers that bypass WAF inspection

Return JSON array:
[
  {{
    "bypass_payload": "the mutated payload",
    "technique": "name of bypass technique used",
    "explanation": "why this bypasses {waf_name}"
  }}
]"""

    client = _get_client()
    try:
        response = await client.chat.completions.create(
            model=os.getenv("DEFAULT_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": "You specialize in WAF bypass techniques. Generate precise bypass payloads."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
        )
        return response.choices[0].message.content or "[]"
    except Exception as e:
        return f"WAF adaptation failed: {e}"


# OpenAI-compatible tool schemas
GENERATE_PAYLOADS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "generate_payloads",
        "description": "Dynamically generate context-aware attack payloads based on the vulnerability type and tech stack. Always prefer this over guessing payloads manually.",
        "parameters": {
            "type": "object",
            "properties": {
                "vuln_type": {
                    "type": "string",
                    "description": "Vulnerability type (e.g., 'SQLi', 'XSS', 'SSTI', 'SSRF', 'LFI', 'XXE', 'IDOR', 'RCE', 'Prototype Pollution', or any specific flaw)"
                },
                "tech_profile": {
                    "type": "string",
                    "description": "JSON string of tech profile from fingerprint_target (frameworks, WAF, auth, etc.)"
                },
                "context": {
                    "type": "string",
                    "description": "Specific context: endpoint URL, parameter name, observed behavior, prior results"
                },
                "count": {
                    "type": "integer",
                    "description": "Number of payloads to generate (default: 15)"
                }
            },
            "required": ["vuln_type"]
        }
    }
}

GENERATE_ENCODING_VARIANTS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "generate_encoding_variants",
        "description": "Generate URL, double-URL, HTML, base64, unicode, and hex-encoded variants of a payload for WAF bypass.",
        "parameters": {
            "type": "object",
            "properties": {
                "payload": {"type": "string", "description": "The original payload to encode."},
                "methods": {"type": "string", "description": "Comma-separated list of encoding methods, or leave empty for all."}
            },
            "required": ["payload"]
        }
    }
}

ADAPT_PAYLOAD_FOR_WAF_SCHEMA = {
    "type": "function",
    "function": {
        "name": "adapt_payload_for_waf",
        "description": "Generate WAF-bypass variants of a payload targeting the specific WAF detected on the target.",
        "parameters": {
            "type": "object",
            "properties": {
                "payload": {"type": "string", "description": "The payload that was blocked."},
                "waf_name": {"type": "string", "description": "WAF product name (e.g., Cloudflare, ModSecurity, Imperva)."},
                "context": {"type": "string", "description": "Additional context about the injection point."}
            },
            "required": ["payload", "waf_name"]
        }
    }
}
