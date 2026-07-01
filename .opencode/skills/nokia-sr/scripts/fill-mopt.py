#!/usr/bin/env python3
"""
fill-mopt.py — Fill MOP-T variables (*{{var}}*) from IP Plan data.

Reads a MOP-T markdown document (with *{{placeholder}}* variables) and
an IP Plan JSON (from parse-ip-plan.py --multi-sheet), replaces variables
it can resolve from the IP Plan, and flags the rest as <<MANUAL:var>>.

Usage:
  fill-mopt.py <MOP-T.md> <IP_PLAN.json> [options]

Options:
  --output FILE    Write filled MOP-T to file (default: stdout)
  --fill-only      Only output the config sections, not the full doc
  --list-vars      List all variables found and their source, then exit
  --pretty         Show detailed resolution info
  -q, --quiet      Suppress warnings
  -h, --help       Show this message
"""
from __future__ import annotations

import json
import re
import sys
from ipaddress import IPv4Network
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# IP Plan → variable resolver
# ---------------------------------------------------------------------------

class IPPlanResolver:
    """Resolve MOP-T variables from a parsed multi-sheet IP Plan."""

    def __init__(self, data: dict[str, Any]):
        self.data = data
        self.loopbacks = data.get("loopbacks", [])
        self.interfaces = data.get("interfaces", [])
        self.vlans = data.get("vlans", [])
        self.subnets = data.get("subnets", [])

        # Build lookup tables
        self._build()

    def _build(self):
        # First device from loopbacks
        self.first_device = self.loopbacks[0]["device"] if self.loopbacks else ""

        # System IP per device: device → IP
        self.sys_ips: dict[str, str] = {
            lo["device"]: lo["address"].split("/")[0]
            for lo in self.loopbacks
        }

        # Management IPs per device from interfaces named "mgmt-grt" and "mgmt-vprn"
        self.mgmt_ips: dict[str, dict] = {}
        for iface in self.interfaces:
            dev = iface.get("device", "")
            if dev not in self.mgmt_ips:
                self.mgmt_ips[dev] = {}
            if iface["interface"] == "mgmt-grt":
                self.mgmt_ips[dev]["grt"] = iface["ip"].split("/")[0]
            elif iface["interface"] == "mgmt-vprn":
                self.mgmt_ips[dev]["vprn"] = iface["ip"].split("/")[0]

        # Subnet ranges from BNG-CGNAT
        self.private_subnets: list[dict] = [
            s for s in self.subnets if s["name"].startswith("PRIV-")
        ]
        self.public_subnets: list[dict] = [
            s for s in self.subnets if s["name"].startswith("PUB-")
        ]

        # OLT info: extract from VLAN names
        self.olts: list[dict] = []
        for v in self.vlans:
            name = v.get("name", "")
            sid = v.get("site", "")
            vlan = v.get("vlan_id")
            # Find matching subnets for this VLAN
            priv = [s for s in self.private_subnets if s.get("vlan") == vlan]
            pub = [s for s in self.public_subnets if s.get("vlan") == vlan]
            self.olts.append({
                "name": name.replace("BNG-", "").rsplit("-", 1)[0] if "-" in name else name,
                "site": sid,
                "vlan": vlan,
                "subscriber_type": name.rsplit("-", 1)[-1] if "-" in name else "",
                "private": priv[0] if priv else {},
                "public": pub[0] if pub else {},
            })

        # Build explicit variable map (var → value)
        self.var_map: dict[str, str] = {}
        self._build_var_map()

    def _build_var_map(self):
        v = self.var_map

        # System ASN (common: 65000 or similar)
        v["asn"] = "65000"

        # System / management IPs (first device = BNG)
        first = self.first_device
        if first:
            v["ip-system"] = self.sys_ips.get(first, "")
            mgmt = self.mgmt_ips.get(first, {})
            v["ip-mgmt"] = mgmt.get("grt", mgmt.get("vprn", ""))

            # Access IP (second device)
            if len(self.loopbacks) > 1:
                v["ip-system-access"] = self.sys_ips.get(
                    self.loopbacks[1]["device"], ""
                )

        # Per-OLT variables
        for i, olt in enumerate(self.olts):
            idx = str(i + 1)  # 1-based
            suffix = f"-olt-{idx}"
            olt_name = olt["name"]
            sub_type = olt.get("subscriber_type", "").lower()

            v[f"vlan{suffix}"] = str(olt["vlan"]) if olt["vlan"] else ""
            v[f"description-olt-{idx}"] = f"OLT-{idx}_{olt['site']}"

            # Subscriber type specific group interfaces
            for st in ["residential", "enterprise", "pyme-premium"]:
                v[f"group-interface-{st}{suffix}"] = f"{st}-{idx}"

            # IP pools from subnet
            priv = olt.get("private", {})
            pub = olt.get("public", {})

            if priv.get("network") and priv.get("prefix"):
                try:
                    net = IPv4Network(f"{priv['network']}/{priv['prefix']}", strict=False)
                    hosts = list(net.hosts())
                    if hosts:
                        v[f"ip-start-private{suffix}"] = str(hosts[0])
                        v[f"ip-end-private{suffix}"] = str(hosts[-1])
                        v[f"ip-gateway{suffix}"] = str(hosts[0])
                except Exception:
                    pass

            if pub.get("network") and pub.get("prefix"):
                try:
                    net = IPv4Network(f"{pub['network']}/{pub['prefix']}", strict=False)
                    hosts = list(net.hosts())
                    if hosts:
                        v[f"ip-start-public{suffix}"] = str(hosts[0])
                        v[f"ip-end-public{suffix}"] = str(hosts[-1])
                except Exception:
                    pass

        # Subscriber type defaults (from first OLT)
        if self.olts:
            first_olt = self.olts[0]
            v["vlan"] = str(first_olt["vlan"]) if first_olt["vlan"] else ""

            priv = first_olt.get("private", {})
            pub = first_olt.get("public", {})
            if priv.get("network") and priv.get("prefix"):
                try:
                    net = IPv4Network(f"{priv['network']}/{priv['prefix']}", strict=False)
                    hosts = list(net.hosts())
                    if hosts:
                        v["ip-start-private"] = str(hosts[0])
                        v["ip-end-private"] = str(hosts[-1])
                        v["ip-gateway"] = str(hosts[0])
                except Exception:
                    pass
            if pub.get("network") and pub.get("prefix"):
                try:
                    net = IPv4Network(f"{pub['network']}/{pub['prefix']}", strict=False)
                    hosts = list(net.hosts())
                    if hosts:
                        v["ip-start-public"] = str(hosts[0])
                        v["ip-end-public"] = str(hosts[-1])
                except Exception:
                    pass

        # Constants
        v["ipoe-session-policy-name"] = "ipoesessionpolicy"
        v["host-connectivy-verify"] = "true"
        v["idle-timeout"] = "300"
        v["connector-id"] = "1"
        v["cat-1"] = "1"
        v["description"] = "BNG-CGNAT Integration"
        v["interface-name"] = "loopback"
        v["ip-address"] = self.sys_ips.get(first, "")
        v["ip-remote"] = ""
        v["first-ip"] = ""

    def resolve(self, varname: str) -> str | None:
        return self.var_map.get(varname)

    def list_vars(self) -> dict[str, str]:
        return dict(self.var_map)

    def unresolved_count(self, all_vars: set[str]) -> int:
        return sum(1 for v in all_vars if v not in self.var_map)


# ---------------------------------------------------------------------------
# MOP-T filler
# ---------------------------------------------------------------------------

VAR_PATTERN_STAR = re.compile(r"\*\{\{(\w+(?:-\w+)*)\}\}\*")
VAR_PATTERN = re.compile(r"\{\{(\w+(?:-\w+)*)\}\}")


def fill_mopt(md_text: str, resolver: IPPlanResolver,
              fill_only: bool = False) -> str:
    lines = md_text.splitlines()
    result: list[str] = []
    in_config_section = False
    config_section_keywords = [
        "config", "configuration", "interface", "bgp", "vprn",
        "service", "port", "routing", "system", "management",
    ]

    for line in lines:
        # Track whether we're in a config section
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", line)
        if heading_match:
            h_text = heading_match.group(2).lower()
            in_config_section = any(kw in h_text for kw in config_section_keywords)

        # Fill *{{var}}* patterns
        def replace_star(m: re.Match) -> str:
            varname = m.group(1)
            val = resolver.resolve(varname)
            if val:
                return val
            return f"<<MANUAL:{varname}>>"

        # Fill {{var}} patterns (without stars)
        def replace_plain(m: re.Match) -> str:
            varname = m.group(1)
            val = resolver.resolve(varname)
            if val:
                return val
            return f"<<MANUAL:{varname}>>"

        line = VAR_PATTERN_STAR.sub(replace_star, line)
        line = VAR_PATTERN.sub(replace_plain, line)

        if fill_only and not in_config_section and not line.startswith("#"):
            continue

        result.append(line)

    return "\n".join(result)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(
        description="Fill MOP-T variables from IP Plan data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("mopt_file", metavar="MOP-T.md",
                    help="MOP-T markdown file with *{{var}}* placeholders")
    ap.add_argument("ip_plan_json", metavar="IP_PLAN.json",
                    help="Parsed IP Plan JSON (from parse-ip-plan.py --multi-sheet)")
    ap.add_argument("--output", "-o", default=None, help="Output file")
    ap.add_argument("--fill-only", action="store_true",
                    help="Only output config sections")
    ap.add_argument("--list-vars", action="store_true",
                    help="List all variables and resolutions")
    ap.add_argument("--pretty", "-p", action="store_true",
                    help="Show detailed resolution info on stderr")
    ap.add_argument("--quiet", "-q", action="store_true",
                    help="Suppress warnings")

    args = ap.parse_args()

    # Load inputs
    mopt_path = Path(args.mopt_file)
    if not mopt_path.exists():
        print(f"error: MOP-T file not found: {mopt_path}", file=sys.stderr)
        sys.exit(1)

    ip_path = Path(args.ip_plan_json)
    if not ip_path.exists():
        print(f"error: IP Plan JSON not found: {ip_path}", file=sys.stderr)
        sys.exit(1)

    md_text = mopt_path.read_text(encoding="utf-8")
    ip_data = json.loads(ip_path.read_text())
    resolver = IPPlanResolver(ip_data)

    # Extract all variables from MOP-T
    all_vars: set[str] = set()
    for m in VAR_PATTERN_STAR.finditer(md_text):
        all_vars.add(m.group(1))
    for m in VAR_PATTERN.finditer(md_text):
        all_vars.add(m.group(1))

    resolved = sum(1 for v in all_vars if resolver.resolve(v))
    unresolved_total = len(all_vars) - resolved

    if args.list_vars:
        res_map = resolver.list_vars()
        print("=== Resolved variables ===")
        for varname in sorted(all_vars):
            val = resolver.resolve(varname)
            if val:
                print(f"  {varname:45s} = {val}")
        print(f"\nTotal: {len(all_vars)} variables")
        print(f"Resolved: {resolved}")
        print(f"Unresolved (need manual): {unresolved_total}")
        sys.exit(0)

    if not args.quiet:
        print(f"Variables: {len(all_vars)} total, "
              f"{resolved} resolved, "
              f"{unresolved_total} need manual input",
              file=sys.stderr)

    # Fill
    filled = fill_mopt(md_text, resolver, fill_only=args.fill_only)

    if args.output:
        Path(args.output).write_text(filled)
        if not args.quiet:
            print(f"Output: {args.output}", file=sys.stderr)
    else:
        print(filled)


if __name__ == "__main__":
    main()
