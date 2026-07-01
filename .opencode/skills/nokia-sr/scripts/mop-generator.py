#!/usr/bin/env python3
"""
mop-generator.py — Generate a Method of Procedure (MOP) from execution results.

Reads the result JSON from config-pusher.py (pre/post state, diff, timestamps)
and produces a formatted MOP markdown document suitable for operational review,
compliance, and handover.

Usage:
  mop-generator.py <result.json> [options]

  result.json   PushResult JSON from config-pusher.py (single or list)

Options:
  --output FILE   Write MOP to file (default: stdout)
  --title TITLE   MOP document title
  --author NAME   MOP author (default: from env GIT_AUTHOR_NAME)
  --org NAME      Organization (default: from result device name)
  --template FILE  Jinja2 template to use (default: built-in)
  --no-rollback   Omit rollback section
  -q, --quiet     Suppress warnings
  -h, --help      Show this message

Environment:
  GIT_AUTHOR_NAME   Default author name
  GIT_COMMIT_HASH   Commit reference for the change
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------------------
# MOP template (built-in)
# ---------------------------------------------------------------------------

MOP_TEMPLATE = """# {title}

|  |  |
| --- | --- |
| Author | {author} |
| Organization | {organization} |
| Document ID | {doc_id} |
| Date | {date} |
| Version | {version} |

---

## 1. Purpose

{summary}

## 2. Devices Affected

{devices}

## 3. Configuration Change

### 3.1 Pre-Change State

{pre_state}

### 3.2 Applied Configuration

```xml
{payload}
```

### 3.3 Configuration Diff

```
{diff}
```

## 4. Verification

### 4.1 Post-Change State

{post_state}

### 4.2 Verification Commands

{verification}

## 5. Rollback

### 5.1 Rollback Procedure

{rollback}

## 6. Execution Timeline

| Step | Timestamp | Duration |
| --- | --- | --- |
{timeline}

## 7. Sign-Off

| Role | Name | Signature | Date |
| --- | --- | --- | --- |
| Implementer | | | |
| Reviewer | | | |
| Approver | | | |
"""


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

class MOPGenerator:
    """Generate MOP from execution result(s)."""

    def __init__(
        self,
        results: list[dict[str, Any]],
        title: str = "",
        author: str = "",
        organization: str = "",
        template: str = "",
    ):
        self.results = results
        self.title = title or "Network Configuration Change"
        self.author = author or os.environ.get("GIT_AUTHOR_NAME", "Unknown")
        self.organization = organization
        self.template = template or MOP_TEMPLATE
        self.doc_id = f"MOP-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

    def generate(self) -> str:
        return self.template.format(
            title=self.title,
            author=self.author,
            organization=self.organization or self._extract_org(),
            doc_id=self.doc_id,
            date=datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC"),
            version="1.0",
            summary=self._build_summary(),
            devices=self._build_devices(),
            pre_state=self._build_pre_state(),
            payload=self._build_payload(),
            diff=self._build_diff(),
            post_state=self._build_post_state(),
            verification=self._build_verification(),
            rollback=self._build_rollback(),
            timeline=self._build_timeline(),
        )

    def _extract_org(self) -> str:
        for r in self.results:
            if r.get("device"):
                parts = r["device"].split("-")
                if len(parts) >= 1:
                    return f"Site: {parts[0]}"
        return "Unknown"

    def _build_summary(self) -> str:
        total = len(self.results)
        succeeded = sum(1 for r in self.results if r.get("success"))
        failed = total - succeeded
        if total == 1:
            r = self.results[0]
            if r.get("success"):
                if r.get("dry_run"):
                    return f"Dry-run change validated successfully on {r.get('device', 'unknown')}."
                return f"Configuration change applied successfully on {r.get('device', 'unknown')}."
            return f"Configuration change FAILED on {r.get('device', 'unknown')}: {r.get('error', 'unknown error')}"
        return (
            f"Configuration change applied to {total} device(s): "
            f"{succeeded} succeeded, {failed} failed."
        )

    def _build_devices(self) -> str:
        lines = []
        for r in self.results:
            device = r.get("device", "unknown")
            status = "SUCCESS" if r.get("success") else "FAILED"
            timestamp = r.get("timestamp", "")[:19]
            duration = r.get("duration_ms", 0)
            lines.append(f"| {device} | {status} | {timestamp} | {duration}ms |")
        header = "| Device | Status | Timestamp | Duration |\n| --- | --- | --- | --- |"
        return header + "\n" + "\n".join(lines)

    def _build_pre_state(self) -> str:
        return self._format_states("pre_state")

    def _build_post_state(self) -> str:
        return self._format_states("post_state")

    def _format_states(self, key: str) -> str:
        parts = []
        for r in self.results:
            device = r.get("device", "unknown")
            states = r.get(key, {}) or {}
            if not states:
                parts.append(f"**{device}**: No state captured.")
                continue
            parts.append(f"### {device}")
            for path, state in states.items():
                parts.append(f"**Path**: `{path}`\n\n```xml\n{state}\n```")
        return "\n\n".join(parts) if parts else "No state captured (verify manually)."

    def _build_payload(self) -> str:
        parts = []
        for r in self.results:
            diff = r.get("diff", "")
            if diff and diff != "(could not compute diff)":
                parts.append(diff)
        return "\n".join(parts) if parts else "No payload recorded."

    def _build_diff(self) -> str:
        parts = []
        for r in self.results:
            device = r.get("device", "unknown")
            diff = r.get("diff", "")
            if diff:
                parts.append(f"[{device}]\n{diff}")
            else:
                parts.append(f"[{device}] No diff available.")
        return "\n\n".join(parts) if parts else "No diff available."

    def _build_verification(self) -> str:
        lines = []
        for r in self.results:
            device = r.get("device", "unknown")
            lines.append(f"**{device}**:")
            lines.append(f"- Verify configuration via MD-CLI: `show configuration | match changed`")
            lines.append(f"- Verify operational state: `show router interface`")
            lines.append(f"- Check alarms: `show system alarms`")
            lines.append("")
        return "\n".join(lines)

    def _build_rollback(self) -> str:
        lines = []
        for r in self.results:
            device = r.get("device", "unknown")
            lines.append(f"**{device}**:")
            lines.append("```")
            lines.append(f"// MD-CLI rollback")
            lines.append(f"admin rollback revert latest-rb")
            lines.append(f"admin rollback compare")
            lines.append(f"admin rollback validate")
            lines.append(f"admin rollback checkpoint-end")
            lines.append("```")
            lines.append("")
        return "\n".join(lines) if lines else "Manual rollback required."

    def _build_timeline(self) -> str:
        lines = []
        for i, r in enumerate(self.results):
            device = r.get("device", "unknown")
            timestamp = r.get("timestamp", "")[:19]
            duration = r.get("duration_ms", 0)
            status = "START" if i == 0 else "COMPLETE"
            lines.append(f"| {i+1}. {device} | {timestamp} | {duration}ms ({status}) |")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    p = argparse.ArgumentParser(description="Generate MOP from execution result")
    p.add_argument("result", type=Path, nargs="?", help="PushResult JSON file")
    p.add_argument("--output", "-o", type=Path, help="Write MOP to file")
    p.add_argument("--title", type=str, help="MOP title")
    p.add_argument("--author", type=str, help="Author name")
    p.add_argument("--org", type=str, help="Organization")
    p.add_argument("--template", type=Path, help="Custom Jinja2 template")
    p.add_argument("--no-rollback", action="store_true", help="Omit rollback section")
    p.add_argument("--quiet", "-q", action="store_true")
    args = p.parse_args()

    if args.result:
        data = json.loads(args.result.read_text())
    else:
        data = json.loads(sys.stdin.read())

    if isinstance(data, dict):
        results = [data]
    elif isinstance(data, list):
        results = data
    else:
        die("Result JSON must be an object or list")

    # Normalize results — ensure they have expected keys
    for r in results:
        r.setdefault("device", "unknown")
        r.setdefault("success", False)
        r.setdefault("dry_run", False)
        r.setdefault("diff", "")
        r.setdefault("pre_state", {})
        r.setdefault("post_state", {})
        r.setdefault("error", "")
        r.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
        r.setdefault("duration_ms", 0)

    author = args.author or os.environ.get("GIT_AUTHOR_NAME", os.environ.get("USER", ""))
    org = args.org or ""

    gen = MOPGenerator(
        results=results,
        title=args.title or "Network Configuration Change",
        author=author,
        organization=org,
    )

    mop_text = gen.generate()

    if args.output:
        args.output.write_text(mop_text)
        if not args.quiet:
            print(f"MOP written to {args.output}", file=sys.stderr)
    else:
        print(mop_text)


if __name__ == "__main__":
    main()
