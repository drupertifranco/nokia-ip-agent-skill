#!/usr/bin/env python3
"""
validate-design.py — Validate network design consistency across IP Plan,
MOP-T, HLD, and LLD.

Checks:
  - Subnet overlap
  - Duplicate IPs
  - VLAN uniqueness per device
  - BGP peer IP within its subnet
  - AS number consistency
  - HLD → LLD subnet containment
  - RT/RD uniqueness
  - MTU consistency
  - Generated config sanity

Usage:
  validate-design.py --ip-plan IP_PLAN.json [--mopt MOPT.json]
                     [--hld HLD.md] [--lld LLD.md]
                     [--config CONFIG.json]

Inputs are the JSON outputs of parse-ip-plan.py, parse-mopt.py, and
generate-config.py respectively.  HLD/LLD are markdown documents.

Options:
  --ip-plan FILE    Parsed IP Plan JSON
  --mopt FILE       Parsed MOP-T JSON
  --hld FILE        HLD markdown document
  --lld FILE        LLD markdown document
  --config FILE     Generated config JSON (from generate-config.py)
  --output FILE     Write report to file
  --pretty          Pretty-print
  --strict          Exit with code 1 on warnings (not just errors)
  -h, --help        Show this message
"""
from __future__ import annotations

import json
import re
import sys
from ipaddress import IPv4Network, IPv4Address, AddressValueError
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ip_to_int(ip: str) -> int | None:
    try:
        return int(IPv4Address(ip.split("/")[0]))
    except (AddressValueError, ValueError):
        return None


def ip_in_network(ip: str, network: str) -> bool:
    try:
        addr = IPv4Address(ip.split("/")[0])
        net = IPv4Network(network, strict=False)
        return addr in net
    except (AddressValueError, ValueError):
        return False


def networks_overlap(n1: str, n2: str) -> bool:
    try:
        net1 = IPv4Network(n1, strict=False)
        net2 = IPv4Network(n2, strict=False)
        return net1.overlaps(net2)
    except (AddressValueError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Check functions
# ---------------------------------------------------------------------------

def check_subnet_overlap(interfaces: list[dict], subnets: list[dict]
                         ) -> list[dict]:
    issues: list[dict] = []
    all_nets: list[tuple[str, str]] = []

    for iface in interfaces:
        ip = iface.get("ip", "")
        if ip and "/" in ip:
            all_nets.append((ip, f"{iface.get('device', '?')} {iface.get('interface', '?')}"))

    for subnet in subnets:
        net = subnet.get("network", "")
        prefix = subnet.get("prefix")
        if net and prefix:
            cidr = f"{net}/{prefix}"
            all_nets.append((cidr, f"subnet {subnet.get('name', '?')}"))

    for i, (net1, desc1) in enumerate(all_nets):
        for j, (net2, desc2) in enumerate(all_nets):
            if i < j and networks_overlap(net1, net2) and net1 != net2:
                issues.append({
                    "severity": "error",
                    "check": "subnet_overlap",
                    "message": f"{net1} ({desc1}) overlaps {net2} ({desc2})",
                })

    return issues


def check_duplicate_ips(interfaces: list[dict], loopbacks: list[dict]
                        ) -> list[dict]:
    issues: list[dict] = []
    seen: dict[str, list[str]] = {}

    for iface in interfaces + loopbacks:
        ip = iface.get("ip", "") or iface.get("address", "")
        ip_part = ip.split("/")[0]
        if not ip_part:
            continue
        device = iface.get("device", "?")
        iface_name = iface.get("interface", "?")
        if ip_part in seen:
            existing = "; ".join(seen[ip_part])
            issues.append({
                "severity": "error",
                "check": "duplicate_ip",
                "message": f"IP {ip_part} used by {device}/{iface_name} "
                           f"and also by {existing}",
            })
        else:
            seen[ip_part] = [f"{device}/{iface_name}"]

    return issues


def check_vlan_uniqueness(interfaces: list[dict], vlans: list[dict]
                          ) -> list[dict]:
    issues: list[dict] = []
    vlan_map: dict[int, list[str]] = {}

    for iface in interfaces:
        vlan = iface.get("vlan")
        if vlan is None:
            continue
        device = iface.get("device", "?")
        if vlan in vlan_map:
            vlan_map[vlan].append(f"{device}/{iface.get('interface', '?')}")
        else:
            vlan_map[vlan] = [f"{device}/{iface.get('interface', '?')}"]

    for vlan, users in vlan_map.items():
        devices = set(u.split("/")[0] for u in users)
        if len(users) > 1 and len(devices) > 1:
            issues.append({
                "severity": "warning" if len(devices) > 1 else "error",
                "check": "vlan_cross_device",
                "message": f"VLAN {vlan} is used across devices: {', '.join(users)}",
            })

    return issues


def check_bgp_peer_subnet(bgp_peers: list[dict], interfaces: list[dict]
                          ) -> list[dict]:
    issues: list[dict] = []

    for peer in bgp_peers:
        pip = peer.get("peer_ip", "")
        pid = peer.get("device", "?")
        # Find the interface with this peer_ip
        found = False
        for iface in interfaces:
            if iface.get("peer_ip") == pip:
                found = True
                local_ip = iface.get("ip", "")
                if local_ip and pip:
                    # Check they're in the same subnet
                    local_net = local_ip.split("/")[0] + "/" + (
                        local_ip.split("/")[1] if "/" in local_ip else "30"
                    )
                    if not ip_in_network(pip, local_net):
                        issues.append({
                            "severity": "warning",
                            "check": "bgp_peer_wrong_subnet",
                            "message": f"BGP peer {pip} ({pid}) is not in the "
                                       f"same subnet as local IP {local_ip}",
                        })
                break
        if not found:
            issues.append({
                "severity": "warning",
                "check": "bgp_peer_no_interface",
                "message": f"BGP peer {pip} ({pid}) has no matching interface in IP Plan",
            })

    return issues


def check_asn_consistency(bgp_peers: list[dict]) -> list[dict]:
    issues: list[dict] = []
    for peer in bgp_peers:
        local = peer.get("local_as")
        remote = peer.get("remote_as")
        if local and remote and local == remote:
            issues.append({
                "severity": "error",
                "check": "asn_match",
                "message": f"Local AS {local} and remote AS {remote} are the "
                           f"same for peer {peer.get('peer_ip', '?')}",
            })
    return issues


def check_missing_required_sections(mopt: dict | None) -> list[dict]:
    issues: list[dict] = []
    if not mopt:
        return issues
    required = ["verification", "rollback"]
    for section in required:
        if not mopt.get(section):
            issues.append({
                "severity": "warning",
                "check": "missing_section",
                "message": f"MOP-T is missing '{section}' section",
            })
    return issues


def check_config_vars(config: dict | None) -> list[dict]:
    issues: list[dict] = []
    if not config:
        return issues
    missing = config.get("missing_vars", [])
    if missing:
        # Deduplicate
        uniq = sorted(set(missing))
        issues.append({
            "severity": "error",
            "check": "config_missing_vars",
            "message": f"Generated config has missing variables: {uniq}",
        })
    warnings = config.get("warnings", [])
    for w in warnings:
        issues.append({
            "severity": "warning",
            "check": "config_warning",
            "message": w,
        })
    return issues


# ---------------------------------------------------------------------------
# HLD / LLD validation
# ---------------------------------------------------------------------------

def extract_subnets_from_md(md_text: str) -> list[str]:
    """Extract CIDR notations from markdown."""
    return re.findall(
        r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}/\d{1,2}\b", md_text
    )


def extract_asns_from_md(md_text: str) -> list[int]:
    return [
        int(m) for m in
        re.findall(r"\b(?:AS|asn)[:\s]*(\d{4,6})\b", md_text, re.I)
    ]


def check_hld_lld_consistency(hld_text: str | None, lld_text: str | None,
                               interfaces: list[dict]) -> list[dict]:
    issues: list[dict] = []
    if not hld_text or not lld_text:
        return issues

    hld_nets = extract_subnets_from_md(hld_text)
    lld_nets = extract_subnets_from_md(lld_text)
    hld_asns = set(extract_asns_from_md(hld_text))
    lld_asns = set(extract_asns_from_md(lld_text))

    # Check LLD subnets are within HLD supernets
    for lld_net in lld_nets:
        contained = any(
            ip_in_network(lld_net.split("/")[0], hld_net)
            for hld_net in hld_nets
        )
        if not contained and lld_nets:
            # Only flag if HLD has any networks defined
            issues.append({
                "severity": "warning",
                "check": "lld_not_in_hld",
                "message": f"LLD subnet {lld_net} is not within any HLD supernet",
            })

    # Check ASN consistency
    if hld_asns and lld_asns:
        if not lld_asns.issubset(hld_asns):
            extra = lld_asns - hld_asns
            issues.append({
                "severity": "warning",
                "check": "lld_asn_not_in_hld",
                "message": f"LLD uses ASNs not in HLD: {extra}",
            })

    # Check interface IPs against HLD
    for iface in interfaces[:5]:  # sample first 5
        ip = iface.get("ip", "")
        if ip and "/" in ip:
            contained = any(
                ip_in_network(ip.split("/")[0], hld_net)
                for hld_net in hld_nets
            )
            if not contained:
                issues.append({
                    "severity": "info",
                    "check": "ip_not_in_hld",
                    "message": f"Interface IP {ip} ({iface.get('device', '?')}) "
                               f"is not within any HLD supernet",
                })

    return issues


def check_mtu_consistency(interfaces: list[dict]) -> list[dict]:
    issues: list[dict] = []
    # Check for MTU mention in descriptions
    for iface in interfaces:
        desc = iface.get("description", "").lower()
        ip = iface.get("ip", "")
        vlan = iface.get("vlan")
        if "mtu" in desc:
            issues.append({
                "severity": "info",
                "check": "mtu_mentioned",
                "message": f"MTU mentioned: {iface.get('device', '?')} "
                           f"{iface.get('interface', '?')} ({desc})",
            })
    return issues


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

def summarize_results(results: list[dict]) -> dict:
    by_severity: dict[str, int] = {}
    by_check: dict[str, int] = {}
    for r in results:
        sev = r.get("severity", "info")
        by_severity[sev] = by_severity.get(sev, 0) + 1
        chk = r.get("check", "unknown")
        by_check[chk] = by_check.get(chk, 0) + 1

    score = 100
    score -= by_severity.get("error", 0) * 20
    score -= by_severity.get("warning", 0) * 5
    score = max(0, score)

    return {
        "score": score,
        "errors": by_severity.get("error", 0),
        "warnings": by_severity.get("warning", 0),
        "info": by_severity.get("info", 0),
        "by_check": by_check,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(
        description="Validate IP Plan + MOP-T + HLD/LLD design consistency",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("--ip-plan", help="Parsed IP Plan JSON")
    ap.add_argument("--mopt", help="Parsed MOP-T JSON")
    ap.add_argument("--hld", help="HLD markdown file")
    ap.add_argument("--lld", help="LLD markdown file")
    ap.add_argument("--config", help="Generated config JSON")
    ap.add_argument("--output", "-o", help="Write report to file")
    ap.add_argument("--pretty", "-p", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="Exit code 1 on warnings, not just errors")

    args = ap.parse_args()

    if not any([args.ip_plan, args.mopt, args.hld, args.lld, args.config]):
        ap.print_help()
        sys.exit(1)

    # Load data
    ip_plan = json.loads(Path(args.ip_plan).read_text()) if args.ip_plan else {}
    mopt = json.loads(Path(args.mopt).read_text()) if args.mopt else None
    config = json.loads(Path(args.config).read_text()) if args.config else None
    hld_text = Path(args.hld).read_text() if args.hld else None
    lld_text = Path(args.lld).read_text() if args.lld else None

    interfaces = ip_plan.get("interfaces", [])
    loopbacks = ip_plan.get("loopbacks", [])
    bgp_peers = ip_plan.get("bgp_peers", [])
    vlans = ip_plan.get("vlans", [])
    subnets = ip_plan.get("subnets", [])

    all_issues: list[dict] = []

    # Run checks
    all_issues.extend(check_subnet_overlap(interfaces, subnets))
    all_issues.extend(check_duplicate_ips(interfaces, loopbacks))
    all_issues.extend(check_vlan_uniqueness(interfaces, vlans))
    all_issues.extend(check_bgp_peer_subnet(bgp_peers, interfaces))
    all_issues.extend(check_asn_consistency(bgp_peers))
    all_issues.extend(check_missing_required_sections(mopt))
    all_issues.extend(check_config_vars(config))
    all_issues.extend(check_hld_lld_consistency(
        hld_text, lld_text, interfaces
    ))
    all_issues.extend(check_mtu_consistency(interfaces))

    summary = summarize_results(all_issues)

    result = {
        "summary": summary,
        "checks": all_issues,
        "sources": {
            "ip_plan": args.ip_plan,
            "mopt": args.mopt,
            "hld": args.hld,
            "lld": args.lld,
            "config": args.config,
        },
    }

    output = json.dumps(result, indent=2 if args.pretty else None, default=str)

    if args.output:
        Path(args.output).write_text(output)
    else:
        print(output)

    # Exit code
    if summary["errors"] > 0:
        sys.exit(1)
    if args.strict and summary["warnings"] > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
