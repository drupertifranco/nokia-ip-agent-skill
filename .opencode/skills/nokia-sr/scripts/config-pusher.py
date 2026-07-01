#!/usr/bin/env python3
"""
config-pusher.py — Push configuration to Nokia SR OS devices via NETCONF.

Connects to one or more SR OS devices, applies configuration payloads,
captures pre/post operational state, and enforces a Human-In-The-Loop
(HITL) approval step before any commit.

Usage:
  config-pusher.py <payload-file> --device <device.json> [options]

  payload-file    XML payload for NETCONF <edit-config>
  --device        Device connection profile (JSON with host, port, user, pass)
  --devices       Multiple-device file (JSON list of device profiles)
  --path-vars     JSON file mapping variable paths to values (multi-device mode)

Options:
  --dry-run       Validate and diff only, no commit
  --no-hitl       Skip human approval (for CI/automated testing)
  --no-verify     Skip post-commit verification
  --pre-op-paths  NETCONF paths to snapshot before change (JSON array)
  --post-op-paths NETCONF paths to verify after commit (JSON array)
  --output DIR    Write state snapshots and result JSON to directory
  --timeout N     NETCONF connection timeout in seconds (default: 30)
  --format FMT    Payload format: xml | json (default: xml)
  -q, --quiet     Suppress warnings
  -h, --help      Show this message

Device profile format:
  {
    "name": "BOG-MDL-BR-NK-001",
    "host": "172.31.0.1",
    "port": 830,
    "username": "admin",
    "password": "...",
    "timeout": 30
  }

Environment:
  NETCONF_USER     Default username (overridden by device profile)
  NETCONF_PASS     Default password (overridden by device profile)
"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from ipaddress import IPv4Network
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

try:
    from ncclient import manager
    from ncclient.xml_ import to_ele
    from ncclient.operations import RPCError
except ImportError:
    sys.exit("ncclient is not installed. Run: pip install ncclient")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


def info(msg: str) -> None:
    print(f"  {msg}")


def xml_pretty(xml_str: str) -> str:
    """Reformat XML string for readable output."""
    try:
        elem = ET.fromstring(xml_str) if isinstance(xml_str, str) else ET.fromstring(xml_str.decode())
        return ET.tostring(elem, encoding="unicode")
    except Exception:
        return str(xml_str)


def rpc_error_str(err: RPCError) -> str:
    return f"{err.tag} [{err.severity}]: {err.message}"


# ---------------------------------------------------------------------------
# Device profile
# ---------------------------------------------------------------------------

@dataclass
class Device:
    name: str
    host: str
    username: str = ""
    password: str = ""
    port: int = 830
    timeout: int = 30

    @classmethod
    def from_dict(cls, d: dict) -> Device:
        return cls(
            name=d.get("name", d.get("host", "unknown")),
            host=d["host"],
            username=d.get("username", os.environ.get("NETCONF_USER", "")),
            password=d.get("password", os.environ.get("NETCONF_PASS", "")),
            port=d.get("port", 830),
            timeout=d.get("timeout", int(os.environ.get("NETCONF_TIMEOUT", "30"))),
        )

    def validate(self) -> None:
        if not self.host:
            raise ValueError("Device host is required")
        if not self.username:
            raise ValueError(f"No username for device '{self.name}'. Set NETCONF_USER env or pass it in the profile.")


def load_devices(path_or_json: str) -> list[Device]:
    """Load device profile(s) from JSON file or inline JSON string."""
    # Try file first, then inline JSON
    try:
        fpath = Path(path_or_json)
        if fpath.is_file() or str(fpath).startswith("/dev/fd/"):
            data = json.loads(fpath.read_text())
        else:
            data = json.loads(path_or_json)
    except (json.JSONDecodeError, FileNotFoundError, PermissionError):
        data = json.loads(path_or_json)
    if isinstance(data, list):
        return [Device.from_dict(d) for d in data]
    return [Device.from_dict(data)]


# ---------------------------------------------------------------------------
# NETCONF session manager
# ---------------------------------------------------------------------------

class NetconfSession:
    """Thin wrapper around ncclient.manager with SR OS-specific operations."""

    def __init__(self, device: Device):
        self.device = device
        self._mgr = None

    def connect(self):
        if self._mgr and self._mgr.connected:
            return
        self.device.validate()
        self._mgr = manager.connect(
            host=self.device.host,
            port=self.device.port,
            username=self.device.username,
            password=self.device.password,
            hostkey_verify=False,
            device_params={"name": "default"},
            timeout=self.device.timeout,
            allow_agent=False,
            look_for_keys=False,
        )

    def close(self):
        if self._mgr:
            try:
                self._mgr.close_session()
            except Exception:
                pass

    # ---- Read operations ----

    def get_config(self, source: str = "running", filter_xpath: str | None = None) -> str:
        opts = {"source": source}
        if filter_xpath:
            if "/" in filter_xpath and not filter_xpath.startswith("/"):
                filter_xpath = f"/{filter_xpath}"
            opts["filter"] = ("xpath", filter_xpath)
        rsp = self._mgr.get_config(**opts)
        return xml_pretty(rsp.data_xml)

    def get(self, filter_xpath: str | None = None) -> str:
        if filter_xpath:
            if "/" in filter_xpath and not filter_xpath.startswith("/"):
                filter_xpath = f"/{filter_xpath}"
            rsp = self._mgr.get(filter=("xpath", filter_xpath))
        else:
            rsp = self._mgr.get()
        return xml_pretty(rsp.data_xml)

    # ---- Write operations ----

    def edit_config(self, payload: str, format: str = "xml") -> None:
        cfg = to_ele(payload) if isinstance(payload, str) else payload
        self._mgr.edit_config(
            target="candidate",
            config=cfg,
            default_operation="merge",
        )

    def validate(self) -> str:
        try:
            rsp = self._mgr.validate(source="candidate")
            return xml_pretty(rsp.xml)
        except RPCError as e:
            raise RuntimeError(f"Validation failed: {rpc_error_str(e)}")

    def compare(self) -> str:
        """Return diff between running and candidate (SR OS custom)."""
        try:
            rsp = self._mgr.dispatch(to_ele("<compare/>"))
            return xml_pretty(rsp.xml if hasattr(rsp, "xml") else str(rsp))
        except Exception:
            try:
                rsp = self._mgr.get_config(source="running")
                running = rsp.data_xml if hasattr(rsp, "data_xml") else str(rsp)
                rsp = self._mgr.get_config(source="candidate")
                candidate = rsp.data_xml if hasattr(rsp, "data_xml") else str(rsp)
                return f"--- RUNNING ---\n{xml_pretty(running)}\n\n+++ CANDIDATE +++\n{xml_pretty(candidate)}"
            except Exception:
                return "(could not compute diff)"

    def commit(self) -> None:
        try:
            self._mgr.commit()
        except RPCError as e:
            raise RuntimeError(f"Commit failed: {rpc_error_str(e)}")

    def discard_changes(self) -> None:
        try:
            self._mgr.discard_changes()
        except RPCError:
            pass


# ---------------------------------------------------------------------------
# State snapshot
# ---------------------------------------------------------------------------

def snapshot_state(session: NetconfSession, paths: list[str] | None) -> dict[str, str]:
    """Capture operational state for given XPath filters."""
    snap: dict[str, str] = {}
    if not paths:
        return snap
    for path in paths:
        try:
            info(f"Snapshot: {path}")
            snap[path] = session.get_config(filter_xpath=path)
        except Exception as e:
            snap[path] = f"<error>{e}</error>"
    return snap


# ---------------------------------------------------------------------------
# HITL approval
# ---------------------------------------------------------------------------

def hitl_approve(diff: str) -> bool:
    """Show diff to user and require explicit approval."""
    print("\n" + "=" * 72)
    print("CONFIGURATION DIFF")
    print("=" * 72)
    print(diff)
    print("=" * 72)
    while True:
        try:
            answer = input("Apply this change? [y/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nAborted.")
            return False
        if answer in ("y", "yes"):
            return True
        if answer in ("", "n", "no"):
            return False
        print("Please answer 'y' (yes) or 'n' (no).")


# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------

@dataclass
class PushResult:
    device: str
    success: bool = False
    dry_run: bool = False
    diff: str = ""
    pre_state: dict[str, str] = field(default_factory=dict)
    post_state: dict[str, str] = field(default_factory=dict)
    error: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    duration_ms: int = 0

    def to_dict(self) -> dict:
        return {
            "device": self.device,
            "success": self.success,
            "dry_run": self.dry_run,
            "diff": self.diff,
            "pre_state": self.pre_state,
            "post_state": self.post_state,
            "error": self.error,
            "timestamp": self.timestamp,
            "duration_ms": self.duration_ms,
        }

    def summary(self) -> str:
        if self.success:
            state = "DRY-RUN" if self.dry_run else "APPLIED"
            return f"  [{self.device}] {state} ({self.duration_ms}ms)"
        return f"  [{self.device}] FAILED: {self.error}"


# ---------------------------------------------------------------------------
# Main push logic
# ---------------------------------------------------------------------------

def push_config(
    device: Device,
    payload: str,
    *,
    pre_paths: list[str] | None = None,
    post_paths: list[str] | None = None,
    dry_run: bool = False,
    no_hitl: bool = False,
    no_verify: bool = False,
    format: str = "xml",
    path_vars: dict[str, str] | None = None,
) -> PushResult:
    t0 = time.time()
    result = PushResult(device=device.name, dry_run=dry_run)

    session = NetconfSession(device)
    try:
        session.connect()
    except Exception as e:
        result.error = f"Connection failed: {e}"
        result.duration_ms = int((time.time() - t0) * 1000)
        return result

    try:
        # 1. Pre-snapshot
        result.pre_state = snapshot_state(session, pre_paths)

        # 2. Apply config to candidate
        try:
            session.edit_config(payload, format=format)
        except RPCError as e:
            result.error = f"Edit failed: {rpc_error_str(e)}"
            result.duration_ms = int((time.time() - t0) * 1000)
            return result

        # 3. Validate
        try:
            session.validate()
            info(f"[{device.name}] Validation passed")
        except Exception as e:
            result.error = f"Validation error: {e}"
            try:
                session.discard_changes()
            except Exception:
                pass
            result.duration_ms = int((time.time() - t0) * 1000)
            return result

        # 4. Diff
        result.diff = session.compare()

        # 5. HITL or dry-run
        if dry_run:
            result.success = True
            session.discard_changes()
            result.duration_ms = int((time.time() - t0) * 1000)
            return result

        if not no_hitl and not hitl_approve(result.diff):
            session.discard_changes()
            result.error = "Rejected by user"
            result.success = False
            result.duration_ms = int((time.time() - t0) * 1000)
            return result

        # 6. Commit
        try:
            session.commit()
            info(f"[{device.name}] Commit successful")
        except Exception as e:
            session.discard_changes()
            result.error = f"Commit failed: {e}"
            result.duration_ms = int((time.time() - t0) * 1000)
            return result

        # 7. Post-snapshot & verify
        if not no_verify and post_paths:
            time.sleep(2)
            result.post_state = snapshot_state(session, post_paths)

        result.success = True

    except Exception as e:
        result.error = str(e)
    finally:
        session.close()
        result.duration_ms = int((time.time() - t0) * 1000)

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    p = argparse.ArgumentParser(description="Push config to Nokia SR OS via NETCONF")
    p.add_argument("payload", type=Path, nargs="?", help="XML payload file (- for stdin)")
    p.add_argument("--device", "-d", type=str, help="Single-device JSON profile (file path or inline JSON)")
    p.add_argument("--devices", type=str, help="Multi-device JSON file (file path or inline JSON)")
    p.add_argument("--path-vars", type=Path, help="JSON mapping variable paths to values")
    p.add_argument("--dry-run", action="store_true", help="Validate and diff only, no commit")
    p.add_argument("--no-hitl", action="store_true", help="Skip human approval")
    p.add_argument("--no-verify", action="store_true", help="Skip post-commit verification")
    p.add_argument("--pre-op-paths", type=str, help="Comma-separated XPath filters for pre-snapshot")
    p.add_argument("--post-op-paths", type=str, help="Comma-separated XPath filters for post snapshot")
    p.add_argument("--output", "-o", type=Path, help="Write result JSON to file/directory")
    p.add_argument("--timeout", type=int, default=30, help="Connection timeout in seconds")
    p.add_argument("--format", type=str, default="xml", choices=("xml", "json"))
    p.add_argument("--quiet", "-q", action="store_true")
    p.add_argument("--list-schemas", action="store_true", help="List YANG schemas and exit")
    args = p.parse_args()

    # Load device(s)
    if args.devices:
        devices = load_devices(args.devices)
    elif args.device:
        devices = load_devices(args.device)
    else:
        die("Must provide --device or --devices")

    # Load payload
    if args.payload:
        if str(args.payload) == "-":
            raw = sys.stdin.read()
        else:
            raw = args.payload.read_text()
    else:
        raw = sys.stdin.read()

    # Apply path variables (substitution)
    path_vars = {}
    if args.path_vars:
        path_vars = json.loads(args.path_vars.read_text())
    for var, val in path_vars.items():
        raw = raw.replace(f"{{{{{var}}}}}", val)

    if args.format == "json":
        raw = json_to_xml(raw)

    # List schemas mode
    if args.list_schemas:
        for d in devices:
            try:
                d.validate()
                with manager.connect(
                    host=d.host, port=d.port,
                    username=d.username, password=d.password,
                    hostkey_verify=False,
                    device_params={"name": "default"},
                    timeout=args.timeout,
                    allow_agent=False, look_for_keys=False,
                ) as m:
                    schemas = m.server_capabilities
                    print(f"\n{d.name} ({d.host}):")
                    for s in schemas:
                        print(f"  {s}")
            except Exception as ex:
                warn(f"[{d.name}] {ex}")
        return

    # Parse XPath filters
    pre_paths = [p.strip() for p in args.pre_op_paths.split(",")] if args.pre_op_paths else None
    post_paths = [p.strip() for p in args.post_op_paths.split(",")] if args.post_op_paths else None

    # Execute sequentially
    results: list[PushResult] = []
    for dev in devices:
        if not args.quiet:
            info(f"Processing {dev.name} ({dev.host})...")
        r = push_config(
            dev, raw,
            pre_paths=pre_paths,
            post_paths=post_paths,
            dry_run=args.dry_run,
            no_hitl=args.no_hitl,
            no_verify=args.no_verify,
            format=args.format,
            path_vars=path_vars,
        )
        results.append(r)
        print(r.summary())
        if not r.success:
            if not args.quiet:
                if not args.dry_run:
                    continue
            # Stop on first failure in non-dry-run mode
            break

    # Write output
    if args.output:
        out_dir = args.output
        if out_dir.suffix in (".json",):
            out_dir.parent.mkdir(parents=True, exist_ok=True)
            out_dir.write_text(json.dumps([r.to_dict() for r in results], indent=2))
        else:
            out_dir.mkdir(parents=True, exist_ok=True)
            for r in results:
                fpath = out_dir / f"{r.device.replace('/', '_')}.json"
                fpath.write_text(json.dumps(r.to_dict(), indent=2))
            if not args.quiet:
                info(f"Results written to {out_dir}/")

    failed = sum(1 for r in results if not r.success)
    if failed:
        sys.exit(1)


def json_to_xml(raw_json: str) -> str:
    """Convert JSON payload to NETCONF XML. Best-effort for simple payloads."""
    import json as _json
    data = _json.loads(raw_json)
    return _dict_to_xml(data)


def _dict_to_xml(data: dict, root_tag: str = "config", ns: str = "urn:ietf:params:xml:ns:netconf:base:1.0") -> str:
    root = ET.Element(ns and f"{{{ns}}}{root_tag}" or root_tag)
    _build_xml(root, data)
    return ET.tostring(root, encoding="unicode")


def _build_xml(parent: ET.Element, data: Any) -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            if key.startswith("@"):
                attrs = value if isinstance(value, dict) else {"value": str(value)}
                for ak, av in attrs.items():
                    parent.set(ak, str(av))
                continue
            if key == "#text":
                parent.text = str(value)
                continue
            elem = ET.SubElement(parent, key)
            _build_xml(elem, value)
    elif isinstance(data, list):
        for item in data:
            _build_xml(parent, item)
    else:
        parent.text = str(data)


if __name__ == "__main__":
    main()
