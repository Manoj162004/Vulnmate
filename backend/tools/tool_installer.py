"""
Tool Installer — Cross-Platform
================================
Auto-checks and installs pentest tools on Windows or Kali/Linux.
Agents call this before running any tool to ensure it's available.
"""
import subprocess
import sys
import shutil
import logging
import json

logger = logging.getLogger("vulnmate.tools.installer")

# Tool definitions: name -> {check_cmd, install_linux, install_windows, description}
TOOL_REGISTRY = {
    "nmap": {
        "description": "Network scanner for port/service discovery",
        "check": "nmap --version",
        "linux": "sudo apt-get install -y nmap",
        "windows": "choco install nmap -y",
        "pip": None,
    },
    "sqlmap": {
        "description": "Automated SQL injection exploitation tool",
        "check": "sqlmap --version",
        "linux": "sudo apt-get install -y sqlmap",
        "windows": "pip install sqlmap",
        "pip": "sqlmap",
    },
    "nikto": {
        "description": "Web server vulnerability scanner",
        "check": "nikto -Version",
        "linux": "sudo apt-get install -y nikto",
        "windows": "choco install nikto -y",
        "pip": None,
    },
    "gobuster": {
        "description": "Directory/file/DNS brute-forcer",
        "check": "gobuster version",
        "linux": "sudo apt-get install -y gobuster",
        "windows": "go install github.com/OJ/gobuster/v3@latest",
        "pip": None,
    },
    "ffuf": {
        "description": "Web fuzzer for directories, parameters, headers",
        "check": "ffuf -V",
        "linux": "go install github.com/ffuf/ffuf/v2@latest",
        "windows": "go install github.com/ffuf/ffuf/v2@latest",
        "pip": None,
    },
    "nuclei": {
        "description": "Template-based vulnerability scanner",
        "check": "nuclei -version",
        "linux": "go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest",
        "windows": "go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest",
        "pip": None,
    },
    "katana": {
        "description": "Next-gen web crawler for JS-rendered sites",
        "check": "katana -version",
        "linux": "go install github.com/projectdiscovery/katana/cmd/katana@latest",
        "windows": "go install github.com/projectdiscovery/katana/cmd/katana@latest",
        "pip": None,
    },
    "subfinder": {
        "description": "Subdomain discovery tool",
        "check": "subfinder -version",
        "linux": "go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest",
        "windows": "go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest",
        "pip": None,
    },
    "httpx": {
        "description": "Fast HTTP probing tool",
        "check": "httpx -version",
        "linux": "go install -v github.com/projectdiscovery/httpx/cmd/httpx@latest",
        "windows": "go install -v github.com/projectdiscovery/httpx/cmd/httpx@latest",
        "pip": None,
    },
    "gau": {
        "description": "Fetch known URLs from AlienVault, Wayback, and Common Crawl",
        "check": "gau --version",
        "linux": "go install github.com/lc/gau/v2/cmd/gau@latest",
        "windows": "go install github.com/lc/gau/v2/cmd/gau@latest",
        "pip": None,
    },
    "dalfox": {
        "description": "XSS scanner — parameter analysis, DOM-based, fuzz scanning",
        "check": "dalfox version",
        "linux": "go install github.com/hahwul/dalfox/v2@latest",
        "windows": "go install github.com/hahwul/dalfox/v2@latest",
        "pip": None,
    },
    "whatweb": {
        "description": "Web technology fingerprinting",
        "check": "whatweb --version",
        "linux": "sudo apt-get install -y whatweb",
        "windows": "gem install whatweb",
        "pip": None,
    },
    "wafw00f": {
        "description": "WAF fingerprinting tool",
        "check": "wafw00f --version",
        "linux": "pip install wafw00f",
        "windows": "pip install wafw00f",
        "pip": "wafw00f",
    },
    "curl": {
        "description": "HTTP request tool",
        "check": "curl --version",
        "linux": "sudo apt-get install -y curl",
        "windows": "choco install curl -y",
        "pip": None,
    },
    "dig": {
        "description": "DNS lookup utility",
        "check": "dig -v",
        "linux": "sudo apt-get install -y dnsutils",
        "windows": "choco install bind-toolsonly -y",
        "pip": None,
    },
    "whois": {
        "description": "WHOIS domain lookup",
        "check": "whois --version",
        "linux": "sudo apt-get install -y whois",
        "windows": "choco install whois -y",
        "pip": None,
    },
}


def _get_platform() -> str:
    """Returns 'windows' or 'linux'."""
    if sys.platform.startswith("win"):
        return "windows"
    return "linux"


def _run_check(check_cmd: str) -> bool:
    """Returns True if tool is available."""
    try:
        result = subprocess.run(
            check_cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
        )
        return result.returncode == 0
    except Exception:
        return False


def check_tool(tool_name: str) -> str:
    """
    Check if a pentest tool is installed.
    Returns status string with installation instructions if missing.
    """
    tool_info = TOOL_REGISTRY.get(tool_name.lower())
    if not tool_info:
        # Check if it's callable from PATH
        path_check = shutil.which(tool_name)
        if path_check:
            return json.dumps({"tool": tool_name, "installed": True, "path": path_check})
        return json.dumps({"tool": tool_name, "installed": False, "error": f"'{tool_name}' not in registry and not found in PATH"})

    # Check via which first (fast)
    if shutil.which(tool_name):
        return json.dumps({"tool": tool_name, "installed": True, "path": shutil.which(tool_name)})

    # Check via command
    available = _run_check(tool_info["check"])
    if available:
        return json.dumps({"tool": tool_name, "installed": True})

    platform = _get_platform()
    install_cmd = tool_info.get(platform, "Unknown platform")
    return json.dumps({
        "tool": tool_name,
        "installed": False,
        "description": tool_info.get("description", ""),
        "install_command": install_cmd,
        "platform": platform,
        "message": f"Tool not found. Run: {install_cmd}"
    })


def install_tool(tool_name: str) -> str:
    """
    Auto-install a pentest tool using the appropriate package manager.
    """
    tool_info = TOOL_REGISTRY.get(tool_name.lower())
    platform = _get_platform()

    if not tool_info:
        # Try pip as fallback
        logger.info(f"Attempting pip install for unknown tool: {tool_name}")
        result = subprocess.run(
            f"pip install {tool_name}",
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=120,
        )
        if result.returncode == 0:
            return json.dumps({"tool": tool_name, "installed": True, "method": "pip", "output": result.stdout[-500:]})
        return json.dumps({"tool": tool_name, "installed": False, "error": result.stderr[-300:]})

    # Check if pip install is preferred
    if tool_info.get("pip"):
        cmd = f"pip install {tool_info['pip']}"
    else:
        cmd = tool_info.get(platform)
        if not cmd:
            return json.dumps({"tool": tool_name, "error": f"No install command for platform: {platform}"})

    logger.info(f"Installing {tool_name}: {cmd}")
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=300,  # 5 min for large installs
        )
        success = result.returncode == 0
        return json.dumps({
            "tool": tool_name,
            "installed": success,
            "command": cmd,
            "stdout": result.stdout[-500:] if result.stdout else "",
            "stderr": result.stderr[-300:] if result.stderr else "",
            "status": "SUCCESS" if success else "FAILED",
        })
    except subprocess.TimeoutExpired:
        return json.dumps({"tool": tool_name, "error": "Install timed out after 5 minutes"})
    except Exception as e:
        return json.dumps({"tool": tool_name, "error": str(e)})


def list_available_tools() -> str:
    """List all tools in the registry with their install status."""
    platform = _get_platform()
    results = []
    for name, info in TOOL_REGISTRY.items():
        is_installed = bool(shutil.which(name))
        results.append({
            "tool": name,
            "installed": is_installed,
            "description": info.get("description", ""),
        })
    return json.dumps({
        "platform": platform,
        "tools": results,
        "installed_count": sum(1 for r in results if r["installed"]),
        "total": len(results),
    }, indent=2)


# OpenAI-compatible tool schemas
CHECK_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "check_tool",
        "description": "Check if a pentest tool (nmap, sqlmap, ffuf, nuclei, etc.) is installed. Always run this before using a tool command.",
        "parameters": {
            "type": "object",
            "properties": {
                "tool_name": {"type": "string", "description": "Tool name to check (e.g., 'nmap', 'sqlmap', 'ffuf', 'nuclei', 'katana')."}
            },
            "required": ["tool_name"]
        }
    }
}

INSTALL_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "install_tool",
        "description": "Auto-install a missing pentest tool using the correct package manager for the current platform (Windows/Linux).",
        "parameters": {
            "type": "object",
            "properties": {
                "tool_name": {"type": "string", "description": "Tool name to install (e.g., 'nmap', 'sqlmap', 'ffuf', 'nuclei')."}
            },
            "required": ["tool_name"]
        }
    }
}
