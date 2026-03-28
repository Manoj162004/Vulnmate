"""
Mission Logger
===============
Structured logging for every autonomous pentesting mission.
- Creates logs/mission_{timestamp}_{target}.log — raw event log
- Creates reports/mission_{timestamp}_{target}.md — professional markdown report
- Thread-safe, async-safe via queue
"""
import json
import logging
import os
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger("vulnmate.tools.mission_logger")


def _sanitize_filename(name: str) -> str:
    """Make a string safe for filenames."""
    return re.sub(r'[^\w\-_.]', '_', name)[:50]


class MissionLogger:
    """
    Manages log file and markdown report for a single mission.
    """
    def __init__(self, target: str, objective: str, base_dir: Optional[str] = None):
        ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        safe_target = _sanitize_filename(target.replace("://", "_").replace("/", "_"))
        self.mission_id = f"{ts}_{safe_target}"
        self.target = target
        self.objective = objective
        self.start_time = datetime.utcnow()
        self._findings: List[dict] = []
        self._events: List[dict] = []
        self._lock = threading.Lock()

        # Setup directories
        if base_dir is None:
            # Use project root logs/reports
            project_root = Path(__file__).parent.parent.parent
            base_dir = str(project_root)

        self.log_dir = Path(base_dir) / "logs"
        self.report_dir = Path(base_dir) / "reports"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.report_dir.mkdir(parents=True, exist_ok=True)

        self.log_path = self.log_dir / f"mission_{self.mission_id}.log"
        self.report_path = self.report_dir / f"mission_{self.mission_id}.md"

        # Write headers
        self._write_log_header()
        logger.info(f"Mission logger initialized: {self.log_path}")

    def _write_log_header(self):
        header = (
            f"{'='*70}\n"
            f"VULNMATE AUTONOMOUS MISSION LOG\n"
            f"Mission ID  : {self.mission_id}\n"
            f"Target      : {self.target}\n"
            f"Objective   : {self.objective}\n"
            f"Started     : {self.start_time.isoformat()}Z\n"
            f"{'='*70}\n\n"
        )
        with open(self.log_path, "w", encoding="utf-8") as f:
            f.write(header)

    def log_event(self, phase: str, agent: str, action: str, result: str):
        """Log a raw event to the .log file."""
        ts = datetime.utcnow().strftime("%H:%M:%S")
        event = {
            "ts": ts,
            "phase": phase,
            "agent": agent,
            "action": action,
            "result": str(result)[:1000],
        }
        with self._lock:
            self._events.append(event)
            line = f"[{ts}] [{phase.upper():<12}] [{agent:<20}] {action}: {str(result)[:200]}\n"
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line)

    def log_finding(self, finding: dict):
        """Record a security finding."""
        finding["timestamp"] = datetime.utcnow().isoformat() + "Z"
        finding["id"] = f"FIND-{len(self._findings)+1:03d}"
        with self._lock:
            self._findings.append(finding)
            self.log_event(
                phase="FINDING",
                agent=finding.get("agent", "unknown"),
                action=f"[{finding.get('severity','?').upper()}] {finding.get('title','Untitled')}",
                result=finding.get("description", "")[:200],
            )
        # Regenerate report after each finding
        self._generate_report()

    def generate_report(self) -> str:
        """Generate and write the markdown report. Returns the report path."""
        self._generate_report()
        return str(self.report_path)

    def _generate_report(self):
        """Internal: write the full markdown report."""
        elapsed = datetime.utcnow() - self.start_time
        elapsed_str = str(elapsed).split(".")[0]

        sev_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
        findings = sorted(self._findings, key=lambda f: sev_order.get(f.get("severity", "").lower(), 5))

        # Count severities
        sev_counts = {}
        for f in findings:
            s = f.get("severity", "info").capitalize()
            sev_counts[s] = sev_counts.get(s, 0) + 1

        lines = [
            "# VulnMate Autonomous Pentest Report\n",
            "---\n",
            "## Mission Overview\n",
            f"| Field | Value |",
            f"|---|---|",
            f"| **Target** | `{self.target}` |",
            f"| **Objective** | {self.objective} |",
            f"| **Mission ID** | `{self.mission_id}` |",
            f"| **Started** | {self.start_time.strftime('%Y-%m-%d %H:%M:%S')} UTC |",
            f"| **Duration** | {elapsed_str} |",
            f"| **Total Findings** | {len(findings)} |",
            "",
            "## Severity Summary\n",
        ]

        for sev in ["Critical", "High", "Medium", "Low", "Info"]:
            count = sev_counts.get(sev, 0)
            emoji = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🔵", "Info": "⚪"}.get(sev, "•")
            if count > 0:
                lines.append(f"- {emoji} **{sev}**: {count}")

        if not findings:
            lines.append("- No findings recorded yet.")

        lines += [
            "",
            "## Findings\n",
        ]

        for finding in findings:
            sev = finding.get("severity", "info").capitalize()
            emoji = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🔵", "Info": "⚪"}.get(sev, "•")
            lines += [
                f"### {emoji} [{sev}] {finding.get('title', 'Untitled')} — `{finding.get('id', '')}`\n",
                f"**Agent**: {finding.get('agent', 'Unknown')}  ",
                f"**Timestamp**: {finding.get('timestamp', '')}  ",
                "",
                f"**Description**: {finding.get('description', 'N/A')}",
                "",
                f"**Affected**: `{finding.get('affected', 'Unknown')}`",
                "",
            ]
            if finding.get("cvss"):
                lines.append(f"**CVSS Score**: {finding['cvss']}")
            if finding.get("cve"):
                lines.append(f"**CVE**: {finding['cve']}")
            if finding.get("poc"):
                lines += ["", "**Proof of Concept**:", "```", str(finding["poc"])[:2000], "```"]
            if finding.get("evidence"):
                lines += ["", "**Evidence**:", "```", str(finding["evidence"])[:1000], "```"]
            if finding.get("remediation"):
                lines += ["", f"**Remediation**: {finding['remediation']}"]
            lines.append("\n---\n")

        lines += [
            "## Mission Timeline\n",
            "| Time | Agent | Phase | Action |",
            "|---|---|---|---|",
        ]
        for ev in self._events[-100:]:  # last 100 events
            safe_result = str(ev.get("result", ""))[:80].replace("|", "\\|").replace("\n", " ")
            lines.append(
                f"| {ev['ts']} | {ev['agent']} | {ev['phase']} | {safe_result} |"
            )

        lines += [
            "",
            "---",
            f"*Generated by VulnMate Autonomous Agent System — {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC*",
        ]

        content = "\n".join(lines)
        with self._lock:
            with open(self.report_path, "w", encoding="utf-8") as f:
                f.write(content)

    def get_paths(self) -> dict:
        return {
            "log": str(self.log_path),
            "report": str(self.report_path),
            "mission_id": self.mission_id,
        }

    def get_summary(self) -> dict:
        return {
            "mission_id": self.mission_id,
            "target": self.target,
            "findings_count": len(self._findings),
            "events_count": len(self._events),
            "log_path": str(self.log_path),
            "report_path": str(self.report_path),
            "elapsed": str(datetime.utcnow() - self.start_time).split(".")[0],
        }


# Global active mission logger (set by orchestrator)
_active_mission: Optional[MissionLogger] = None


def get_active_mission() -> Optional[MissionLogger]:
    return _active_mission


def start_mission(target: str, objective: str, base_dir: Optional[str] = None) -> str:
    """Start a new mission logger session. Returns paths as JSON."""
    global _active_mission
    _active_mission = MissionLogger(target, objective, base_dir)
    return json.dumps(_active_mission.get_paths(), indent=2)


def log_finding_to_active(finding: dict) -> str:
    """Log a finding to the active mission."""
    if _active_mission:
        _active_mission.log_finding(finding)
        return json.dumps({"status": "logged", "finding_id": finding.get("id", "?")})
    return json.dumps({"status": "no_active_mission"})


LOG_FINDING_SCHEMA = {
    "type": "function",
    "function": {
        "name": "log_finding_to_active",
        "description": "Log a confirmed security finding to the active mission report.",
        "parameters": {
            "type": "object",
            "properties": {
                "finding": {
                    "type": "object",
                    "description": "Finding object with keys: title, severity (critical/high/medium/low/info), description, affected, agent, poc, evidence, remediation, cvss, cve",
                }
            },
            "required": ["finding"]
        }
    }
}
