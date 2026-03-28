"""
Tools Package — V4 Elite
=========================
Exports all tool functions and OpenAI-compatible schemas.
All agents pull from this central registry.
"""
# ── Core tools ────────────────────────────────────────────────────────────────
from .terminal import execute_command, EXECUTE_COMMAND_SCHEMA
from .network import http_request, HTTP_REQUEST_SCHEMA

# ── Tech stack intelligence ──────────────────────────────────────────────────
from .tech_stack_intel import fingerprint_target, FINGERPRINT_TARGET_SCHEMA

# ── Dynamic payload engine ───────────────────────────────────────────────────
from .dynamic_payload_engine import (
    generate_payloads, GENERATE_PAYLOADS_SCHEMA,
    generate_encoding_variants, GENERATE_ENCODING_VARIANTS_SCHEMA,
    adapt_payload_for_waf, ADAPT_PAYLOAD_FOR_WAF_SCHEMA,
)

# ── Online research tools ─────────────────────────────────────────────────────
from .online_research_tool import (
    search_cves, SEARCH_CVES_SCHEMA,
    search_exploitdb, SEARCH_EXPLOITDB_SCHEMA,
    search_github_pocs, SEARCH_GITHUB_POCS_SCHEMA,
    search_hackerone_reports, SEARCH_HACKERONE_SCHEMA,
)

# ── Tool installer ─────────────────────────────────────────────────────────────
from .tool_installer import (
    check_tool, CHECK_TOOL_SCHEMA,
    install_tool, INSTALL_TOOL_SCHEMA,
    list_available_tools,
)

# ── Mission logger ─────────────────────────────────────────────────────────────
from .mission_logger import (
    log_finding_to_active, LOG_FINDING_SCHEMA,
    start_mission, get_active_mission,
)

# ── Tool map (name → callable) ─────────────────────────────────────────────────
TOOL_MAP = {
    # Core
    "execute_command": execute_command,
    "http_request": http_request,
    # Intel
    "fingerprint_target": fingerprint_target,
    # Payload engine
    "generate_payloads": generate_payloads,
    "generate_encoding_variants": generate_encoding_variants,
    "adapt_payload_for_waf": adapt_payload_for_waf,
    # Research
    "search_cves": search_cves,
    "search_exploitdb": search_exploitdb,
    "search_github_pocs": search_github_pocs,
    "search_hackerone_reports": search_hackerone_reports,
    # Installer
    "check_tool": check_tool,
    "install_tool": install_tool,
    # Logging
    "log_finding_to_active": log_finding_to_active,
}

# ── All schemas (for agents that use all tools) ────────────────────────────────
ALL_TOOL_SCHEMAS = [
    EXECUTE_COMMAND_SCHEMA,
    HTTP_REQUEST_SCHEMA,
    FINGERPRINT_TARGET_SCHEMA,
    GENERATE_PAYLOADS_SCHEMA,
    GENERATE_ENCODING_VARIANTS_SCHEMA,
    ADAPT_PAYLOAD_FOR_WAF_SCHEMA,
    SEARCH_CVES_SCHEMA,
    SEARCH_EXPLOITDB_SCHEMA,
    SEARCH_GITHUB_POCS_SCHEMA,
    SEARCH_HACKERONE_SCHEMA,
    CHECK_TOOL_SCHEMA,
    INSTALL_TOOL_SCHEMA,
    LOG_FINDING_SCHEMA,
]
