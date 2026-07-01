#!/usr/bin/env python3
"""
parse-mopt.py — Parse MOP-T (Method of Procedure — Technical) document
into structured requirements JSON.

Reads a markdown MOP-T (pre-converted from Word/PDF), classifies each
section by heading keywords, and extracts interfaces, BGP peers, VLANs,
services, verification commands, and rollback steps.

Usage:
  parse-mopt.py <file.md> [options]

Options:
  --output FILE     Write JSON to FILE instead of stdout
  --pretty          Pretty-print JSON output
  --require-all     Fail if any critical section is missing
  -h, --help        Show this message
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Section classifiers
# ---------------------------------------------------------------------------

# Headings that identify each section interest
SECTION_KEYWORDS: dict[str, list[str]] = {
    "meta": [
        "scope", "alcance", "destino", "objetivo", "objective",
        "titulo", "title", "descripcion", "description", "summary",
    ],
    "topology": [
        "topologia", "topology", "diagrama", "network", "red",
        "esquema", "layout",
    ],
    "interfaces": [
        "interface", "puerto", "port", "interfaz",
        "enlace", "link",
    ],
    "bgp": [
        "bgp", "routing", "protocolos", "protocols",
        "peering", "vecino", "neighbor",
    ],
    "services": [
        "vprn", "vrf", "l3vpn", "service", "servicio",
        "network-instance", "l2vpn", "vpls", "evpn",
    ],
    "vlan": [
        "vlan", "vlan tagging", "tagging", "etiquetado",
    ],
    "ip_addressing": [
        "ip", "direccionamiento", "addressing",
        "subnet", "subred", "segmento",
    ],
    "verification": [
        "verificacion", "verification", "validation",
        "validacion", "post-check", "postcheck",
        "comprobacion", "testing",
    ],
    "rollback": [
        "rollback", "backout", "reversion", "reversión",
        "undo", "deshacer", "retorno",
    ],
    "risk": [
        "riesgo", "risk", "impacto", "impact",
        "criticidad", "criticality",
    ],
    "approval": [
        "aprobacion", "approval", "cambio", "change",
        "fecha", "date", "sign-off", "signoff",
    ],
    "config": [
        "configuracion", "configuration", "config",
        "comandos", "commands",
    ],
}


def classify_heading(heading: str) -> list[str]:
    hl = heading.lower().strip()
    matches: list[str] = []
    for section, keywords in SECTION_KEYWORDS.items():
        for kw in keywords:
            if kw in hl:
                matches.append(section)
                break
    return matches


# ---------------------------------------------------------------------------
# IP / interface pattern extraction
# ---------------------------------------------------------------------------

IP_PATTERN = re.compile(
    r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?:/\d{1,2})?\b"
)

INTERFACE_PATTERN_SROS = re.compile(
    r"(?<!\d)(?:[1-9]\d?/)?\d{1,2}/[a-z0-9]\d?(?:/\d{1,2})?(?![\d/])"
)
INTERFACE_PATTERN_SRL = re.compile(
    r"\bethernet-\d{1,2}/\d{1,2}\.\d+\b"
)

ASN_PATTERN = re.compile(r"\b(?:AS|asn|ASN)[:\s]*(\d{4,})\b", re.I)
BGP_PEER_PATTERN = re.compile(
    r"\b(?:neighbor|peer|vecino)\s+(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b",
    re.I,
)
ASN_DIRECT_PATTERN = re.compile(
    r"\b(?:peer-as|remote-as|local-as|as)[:\s]*(\d{4,})\b", re.I
)

VLAN_PATTERN = re.compile(
    r"\b(?:vlan|vid|tag)[:\s]*(\d{1,4})\b", re.I
)

VRF_PATTERN = re.compile(
    r"\b(?:vprn|vrf|network-instance)[:\s]*(\S+)\b", re.I
)


def extract_ips(text: str) -> list[str]:
    return list(set(IP_PATTERN.findall(text)))


def extract_interfaces(text: str) -> list[str]:
    sros = INTERFACE_PATTERN_SROS.findall(text)
    srl = INTERFACE_PATTERN_SRL.findall(text)
    return list(set(sros + srl))


def extract_asns(text: str) -> list[int]:
    return [int(m) for m in ASN_PATTERN.findall(text)]


def extract_bgp_peers(text: str) -> list[dict]:
    peers: list[dict] = []
    for m in BGP_PEER_PATTERN.finditer(text):
        peers.append({"peer_ip": m.group(1)})
    return peers


def extract_asns_direct(text: str) -> list[dict]:
    """Extract AS numbers with context (which AS they belong to)."""
    results: list[dict] = []
    for m in ASN_DIRECT_PATTERN.finditer(text):
        line_start = max(0, m.start() - 60)
        line_end = min(len(text), m.end() + 60)
        context = text[line_start:line_end]
        context_lower = context.lower()
        kind = "unknown"
        if "local" in context_lower and "as" in context_lower:
            kind = "local"
        elif "remote" in context_lower or "peer" in context_lower:
            kind = "remote"
        results.append({
            "asn": int(m.group(1)),
            "kind": kind,
            "context": context.strip(),
        })
    return results


def extract_vlans(text: str) -> list[int]:
    return [int(m) for m in VLAN_PATTERN.findall(text)]


def extract_vrfs(text: str) -> list[str]:
    return list(set(VRF_PATTERN.findall(text)))


# ---------------------------------------------------------------------------
# Line-based extraction in "config" sections
# ---------------------------------------------------------------------------

def extract_config_blocks(text: str) -> list[dict]:
    blocks: list[dict] = []
    # Look for fenced code blocks that contain CLI commands
    code_blocks = re.findall(
        r"```(?:\w*)\n(.+?)```", text, re.DOTALL
    )
    for cb in code_blocks:
        lines = cb.strip().splitlines()
        for line in lines:
            line_stripped = line.strip()
            if not line_stripped or line_stripped.startswith("#"):
                continue
            ips = extract_ips(line_stripped)
            ifaces = extract_interfaces(line_stripped)
            if ips or ifaces:
                blocks.append({
                    "type": "config_line",
                    "raw": line_stripped,
                    "ips": ips,
                    "interfaces": ifaces,
                })
    return blocks


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------

def parse_mopt(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    sections: dict[str, list[str]] = {}
    current_section = "preamble"
    current_lines: list[str] = []

    for line in lines:
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", line)
        if heading_match:
            if current_lines:
                sections[current_section] = current_lines
            level = len(heading_match.group(1))
            heading_text = heading_match.group(2)
            classifications = classify_heading(heading_text)
            current_section = (
                classifications[0] if classifications else f"h{level}_{heading_text[:30]}"
            )
            current_lines = [f"# {heading_text}"]
        else:
            current_lines.append(line)

    if current_lines:
        sections[current_section] = current_lines

    # Extract title from first heading
    title = ""
    for s_lines in sections.values():
        for sl in s_lines:
            tm = re.match(r"^#\s+(.+)$", sl)
            if tm:
                title = tm.group(1)
                break
        if title:
            break

    # Classify content
    result: dict[str, Any] = {
        "metadata": {
            "title": title,
            "sections_found": list(sections.keys()),
            "target_nos": None,
            "risk_level": None,
        },
        "services": [],
        "interfaces": [],
        "bgp_peers": [],
        "vlans": [],
        "verification": [],
        "rollback": [],
        "config_blocks": [],
        "_warnings": [],
    }

    all_text = "\n".join(lines)
    all_ips = extract_ips(all_text)
    all_ifs = extract_interfaces(all_text)
    all_asns = extract_asns(all_text)
    all_peers = extract_bgp_peers(all_text)
    all_vlans = extract_vlans(all_text)
    all_vrfs = extract_vrfs(all_text)

    # -- Detect NOS --
    sros_hints = sum(
        1 for kw in (
            "configure router", "/configure", "config router",
            "tiMOS", "md-cli", "classic-cli",
        ) if kw in all_text.lower()
    )
    srl_hints = sum(
        1 for kw in (
            "enter candidate", "commit now", "srlinux", "sr_linux",
            "set /", "network-instance default",
            "/system", "/interface",
        ) if kw in all_text.lower()
    )
    if sros_hints > srl_hints:
        result["metadata"]["target_nos"] = "sros"
    elif srl_hints > sros_hints:
        result["metadata"]["target_nos"] = "srlinux"
    elif sros_hints and srl_hints:
        result["metadata"]["target_nos"] = "both"
    else:
        result["metadata"]["target_nos"] = "unknown"
        result["_warnings"].append(
            "Could not detect NOS from MOP-T content. "
            "Specify with --nos sros|srlinux"
        )

    # -- Risk level (heuristic) --
    risk_keywords = {
        "high": ["critical", "high risk", "mayor", "alto riesgo",
                 "outage", "corte", "interrupcion"],
        "medium": ["medium", "medio", "riesgo medio",
                   "maintenance", "mantenimiento"],
        "low": ["low", "bajo", "sin impacto", "no impact",
                "standard", "rutinario"],
    }
    for level, kws in risk_keywords.items():
        if any(kw in all_text.lower() for kw in kws):
            result["metadata"]["risk_level"] = level
            break

    # -- Services from "services" / "config" sections --
    extracted_peers = set()
    extracted_vlans_set = set()

    for ip in all_ips:
        vrf_assoc = ""
        for vrf in all_vrfs:
            if vrf.lower() in all_text.lower():
                vrf_assoc = vrf
                break

        iface_assoc = ""
        for iface in all_ifs:
            if iface in all_text:
                iface_assoc = iface
                break

        svc: dict[str, Any] = {
            "type": "unknown",
            "ip": ip,
            "interface": iface_assoc,
            "vrf": vrf_assoc,
        }

        # Check if this IP appears in a BGP context
        for peer in all_peers:
            if peer["peer_ip"] in ip:
                svc["type"] = "bgp"
                svc["peer_ip"] = peer["peer_ip"]
                svc["interface"] = iface_assoc
                for asn in all_asns:
                    svc.setdefault("as_numbers", []).append(asn)
                break

        if not svc.get("peer_ip") and iface_assoc:
            svc["type"] = "interface"

        result["services"].append(svc)

    # -- BGP peers --
    for peer in all_peers:
        p_ip = peer["peer_ip"]
        if p_ip not in extracted_peers:
            extracted_peers.add(p_ip)
            entry: dict[str, Any] = {
                "peer_ip": p_ip,
                "local_as": None,
                "remote_as": None,
            }
            # Find AS numbers near this peer IP (search ±5 lines)
            peer_line_idx = None
            for i, l in enumerate(lines):
                if l.strip().startswith("#"):
                    continue
                if p_ip in l:
                    peer_line_idx = i
                    break
            if peer_line_idx is not None:
                start = max(0, peer_line_idx - 5)
                end = min(len(lines), peer_line_idx + 6)
                peer_context = "\n".join(lines[start:end])
            else:
                peer_context = "\n".join(l for l in lines if p_ip in l)
            asns_direct = extract_asns_direct(peer_context)
            for a in asns_direct:
                if a["kind"] == "local":
                    entry["local_as"] = a["asn"]
                elif a["kind"] == "remote":
                    entry["remote_as"] = a["asn"]
            # Fallback: plain AS numbers
            if entry["local_as"] is None and entry["remote_as"] is None:
                asns = extract_asns(peer_context)
                if asns:
                    entry["local_as"] = asns[0]
                    if len(asns) > 1:
                        entry["remote_as"] = asns[-1]
            # Last resort: scan entire document for AS numbers
            if entry["local_as"] is None or entry["remote_as"] is None:
                all_asns = extract_asns(all_text)
                # Deduplicate ordered ASNs
                seen = set()
                uniq = []
                for a in all_asns:
                    if a not in seen:
                        seen.add(a)
                        uniq.append(a)
                if entry["local_as"] is None and uniq:
                    entry["local_as"] = uniq[0]
                if entry["remote_as"] is None and len(uniq) > 1:
                    # Pick the AS that differs from local
                    for a in uniq[1:]:
                        if a != entry["local_as"]:
                            entry["remote_as"] = a
                            break
            result["bgp_peers"].append(entry)

    # -- VLANs --
    for vlan_id in all_vlans:
        if vlan_id not in extracted_vlans_set:
            extracted_vlans_set.add(vlan_id)
            result["vlans"].append({"vlan_id": vlan_id})

    # -- Verification from "verification" section --
    if "verification" in sections:
        verif_text = "\n".join(sections["verification"])
        result["verification"] = [
            l.strip() for l in verif_text.splitlines()
            if l.strip() and not l.startswith("#")
        ]

    # -- Rollback from "rollback" section --
    if "rollback" in sections:
        rb_text = "\n".join(sections["rollback"])
        result["rollback"] = [
            l.strip() for l in rb_text.splitlines()
            if l.strip() and not l.startswith("#")
        ]

    # -- Config blocks --
    result["config_blocks"] = extract_config_blocks(all_text)

    # -- Warnings for missing sections --
    critical_sections = ["verification"]
    for cs in critical_sections:
        if cs not in sections:
            result["_warnings"].append(
                f"Missing section: {cs} (not found in MOP-T)"
            )

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(
        description="Parse MOP-T markdown → structured JSON",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("file", metavar="FILE.md", help="MOP-T file (markdown)")
    ap.add_argument("--output", "-o", default=None, help="Output JSON file")
    ap.add_argument("--pretty", "-p", action="store_true",
                    help="Pretty-print JSON")
    ap.add_argument("--require-all", action="store_true",
                    help="Fail if any critical section is missing")

    args = ap.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"error: file not found: {path}", file=sys.stderr)
        sys.exit(1)

    text = path.read_text(encoding="utf-8")
    result = parse_mopt(text)

    if args.require_all and result["_warnings"]:
        for w in result["_warnings"]:
            print(f"warning: {w}", file=sys.stderr)
        print("error: --require-all not satisfied", file=sys.stderr)
        sys.exit(1)

    json_str = json.dumps(result, indent=2 if args.pretty else None, default=str)
    if args.output:
        Path(args.output).write_text(json_str)
    else:
        print(json_str)


if __name__ == "__main__":
    main()
