#!/usr/bin/env python3
"""
generate-config.py — Fill configuration templates from parsed IP Plan + MOP-T
variables, and produce ready-to-apply config scripts.

Usage:
  generate-config.py <vars.json> [options]

Options:
  --template NAME   Template to use (bgp-customer-peering | vprn-customer |
                    interface-lag | auto).  Default: auto
  --nos NOS         sros | srlinux | both (default: both)
  --rollback        Also generate rollback/reverse config
  --output-dir DIR  Write output files instead of stdout
  --pretty          Pretty-print
  -h, --help        Show this message

Input JSON can be:
  - A flat dict of { "var_name": "value", ... }
  - An array of dicts (generates one config block per item for sequence
    templates like BGP peers)
  - The full output of parse-ip-plan.py (auto-extracts vars)

The script auto-detects which template to use based on variable names.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Template registry
# ---------------------------------------------------------------------------

SKILL_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_ROOT / "references" / "config-templates"

TEMPLATE_INFO: dict[str, dict[str, Any]] = {
    "bgp-customer-peering": {
        "file": "bgp-customer-peering.md",
        "description": "eBGP single peer",
        "required_vars": ["local_as", "remote_as", "neighbor_ip", "local_ip"],
        "auto_keys": ["peer_ip", "local_as", "remote_as"],
        "repeatable": True,  # one instance per BGP peer
    },
    "vprn-customer": {
        "file": "vprn-customer.md",
        "description": "VPRN / L3VPN per customer",
        "required_vars": ["vprn_id", "vprn_name", "vrf_target",
                          "ce_ip", "ce_remote_ip", "customer_as"],
        "auto_keys": ["vrf", "vprn_name", "vrf_target"],
        "repeatable": True,
    },
    "interface-lag": {
        "file": "interface-lag.md",
        "description": "Link Aggregation (LACP bundle)",
        "required_vars": ["lag_id", "port_count", "member_ports"],
        "auto_keys": ["lag", "lag_id"],
        "repeatable": True,
    },
}


# ---------------------------------------------------------------------------
# Variable extraction from IP Plan / MOP-T JSON
# ---------------------------------------------------------------------------

def extract_flat_vars(data: dict[str, Any]) -> dict[str, Any]:
    """Flatten IP Plan + MOP-T JSON into a flat var→value map."""
    flat: dict[str, Any] = {}

    # Direct values
    for key in ("_meta", "subnets", "loopbacks", "interfaces",
                 "bgp_peers", "vlans", "services",
                 "verification", "rollback"):
        if key in data:
            flat[key] = data[key]

    # Top-level scalar values
    for k, v in data.items():
        if not isinstance(v, (dict, list)):
            flat[k] = v

    # Metadata
    meta = data.get("_meta", {})
    if isinstance(meta, dict):
        flat.update({f"_meta.{k}": v for k, v in meta.items() if not isinstance(v, (dict, list))})

    return flat


def build_var_table(template_name: str, ip_plan_data: dict[str, Any],
                    mopt_data: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """
    Build a list of variable dicts (one per template instance) from
    the IP Plan and MOP-T parsed data.
    """
    peers = ip_plan_data.get("bgp_peers", [])
    interfaces = ip_plan_data.get("interfaces", [])
    loopbacks = ip_plan_data.get("loopbacks", [])
    vlans_list = ip_plan_data.get("vlans", [])
    subnets = ip_plan_data.get("subnets", [])

    mopt_peers = mopt_data.get("bgp_peers", []) if mopt_data else []
    mopt_services = mopt_data.get("services", []) if mopt_data else []

    # Merge MOP-T peers into IP Plan peers (MOP-T overrides)
    peer_map: dict[str, dict] = {}
    for p in peers:
        key = p.get("peer_ip", "")
        if key:
            peer_map[key] = dict(p)
    for p in mopt_peers:
        key = p.get("peer_ip", "")
        if key:
            peer_map[key] = dict(p)
            peer_map[key].pop("local_as", None)
            if p.get("local_as"):
                peer_map[key]["local_as"] = p["local_as"]
            if p.get("remote_as"):
                peer_map[key]["remote_as"] = p["remote_as"]

    merged_peers = list(peer_map.values())

    # Find router-id from loopbacks
    router_id = ""
    for lb in loopbacks:
        addr = lb.get("address", "").split("/")[0]
        if addr:
            router_id = addr
            break

    # Build interface lookup: peer_ip → interface info
    iface_by_peer: dict[str, dict] = {}
    for iface in interfaces:
        pip = iface.get("peer_ip", "")
        if pip:
            iface_by_peer[pip] = iface

    # Build variable rows
    rows: list[dict[str, Any]] = []

    if template_name == "bgp-customer-peering":
        if not merged_peers:
            return rows
        for peer in merged_peers:
            pip = peer.get("peer_ip", "")
            iface_info = iface_by_peer.get(pip, {})
            local_ip = iface_info.get("ip", "")
            local_ip_part = local_ip.split("/")[0]
            description = iface_info.get("description",
                                          peer.get("description", ""))
            vrf = iface_info.get("vrf", peer.get("vrf", "Base"))
            ifname = iface_info.get("interface", "")

            # SRL uses ethernet-<slot>/<port>/<channel>; the template
            # already has "ethernet-1/" so strip the slot from ifname.
            ifname_parts = ifname.split("/")
            ifname_srl = "/".join(ifname_parts[1:]) if len(ifname_parts) > 1 else ifname
            rows.append({
                "local_as": peer.get("local_as", ""),
                "remote_as": peer.get("remote_as", ""),
                "neighbor_ip": pip,
                "local_ip": local_ip,
                "local_ip_ip_part": local_ip_part,
                "local_interface_name": f"to-{description}" if description else f"to-{pip}",
                "local_port": ifname,
                "local_port_number": ifname_srl,
                "neighbor_description": description,
                "router_id": router_id,
                "import_policy": peer.get("import_policy", ""),
                "export_policy": peer.get("export_policy", ""),
                "password": peer.get("password", ""),
                "vrf": vrf,
                "subif_id": ifname.split(".")[-1] if "." in ifname else "0",
            })

    elif template_name == "vprn-customer":
        # Try to infer VPRNs from interfaces that have a vrf
        vrf_map: dict[str, dict] = {}
        for iface in interfaces:
            vrf_name = iface.get("vrf", "")
            if vrf_name and vrf_name != "Base":
                if vrf_name not in vrf_map:
                    vrf_map[vrf_name] = {
                        "vprn_name": vrf_name,
                        "ce_interface": iface.get("interface", ""),
                        "ce_ip": iface.get("ip", ""),
                        "ce_ip_ip_part": iface.get("ip", "").split("/")[0],
                        "ce_remote_ip": iface.get("peer_ip", ""),
                        "vrf_target": f"target:65000:{hash(vrf_name) % 10000 + 1000}",
                        "rd": f"65000:{hash(vrf_name) % 10000 + 1000}",
                        "vprn_id": hash(vrf_name) % 10000 + 1000,
                        "customer_as": "",
                        "local_as": "",
                        "router_id": router_id,
                        "description": iface.get("description", ""),
                    }
        # MOP-T may have additional services
        for svc in mopt_services:
            svc_name = svc.get("vrf", "") or svc.get("name", "")
            if svc_name and svc_name not in vrf_map:
                vrf_map[svc_name] = {
                    "vprn_name": svc_name,
                    "ce_interface": svc.get("interface", ""),
                    "ce_ip": svc.get("ip", ""),
                    "ce_ip_ip_part": svc.get("ip", "").split("/")[0],
                    "ce_remote_ip": svc.get("peer_ip", ""),
                    "vrf_target": f"target:65000:{hash(svc_name) % 10000 + 1000}",
                    "rd": f"65000:{hash(svc_name) % 10000 + 1000}",
                    "vprn_id": hash(svc_name) % 10000 + 1000,
                    "customer_as": "",
                    "local_as": "",
                    "router_id": router_id,
                    "description": svc.get("description", ""),
                }
        rows = list(vrf_map.values())

    elif template_name == "interface-lag":
        # Interface LAG is harder to auto-detect from IP Plan alone.
        # We need explicit LAG variables; create one stub row.
        if not any(k.startswith("lag") for k in data if isinstance(data, dict)):
            # No LAG data; return single generic instance
            rows.append({
                "lag_id": "1",
                "lag_description": "LAG bundle",
                "port_speed": "100",
                "port_count": "2",
                "member_ports": "1/1/1, 1/1/2",
                "mode": "active",
                "lacp_timeout": "fast",
                "min_links": "1",
                "mtu": "9212",
            })
        else:
            rows.append(data if isinstance(data, dict) else {})

    return rows


# ---------------------------------------------------------------------------
# Template filling
# ---------------------------------------------------------------------------

VAR_PATTERN = re.compile(r"\{\{(\w+)\}\}")


def fill_template(template_text: str, variables: dict[str, Any],
                  optional_vars: set[str] | None = None) -> str:
    def replacer(m: re.Match) -> str:
        varname = m.group(1)
        value = variables.get(varname)
        if value is None or value == "":
            return f"<<MISSING:{varname}>>"
        return str(value)

    filled = VAR_PATTERN.sub(replacer, template_text)

    # Remove lines containing MISSING for optional vars
    if optional_vars:
        lines = filled.splitlines()
        cleaned = []
        for line in lines:
            # Check if line has a MISSING that is optional
            for miss in re.findall(r"<<MISSING:(\w+)>>", line):
                if miss in optional_vars:
                    break
            else:
                cleaned.append(line)
        filled = "\n".join(cleaned)
        # Trim trailing blank lines
        filled = filled.rstrip() + "\n"

    return filled


def extract_code_blocks(md_text: str, lang_filter: str | None = None) -> list[dict[str, str]]:
    """Extract fenced code blocks from markdown."""
    blocks: list[dict[str, str]] = []
    pattern = re.compile(
        r"```([\w-]*)\n(.+?)```", re.DOTALL
    )
    for m in pattern.finditer(md_text):
        lang = m.group(1).lower()
        code = m.group(2).strip()
        if lang_filter and lang != lang_filter:
            continue
        blocks.append({"lang": lang, "code": code})
    return blocks


def generate_config(
    template_name: str,
    var_rows: list[dict[str, Any]],
    nos: str = "both",
    with_rollback: bool = False,
) -> dict[str, Any]:
    """Generate config from template + variables."""
    info = TEMPLATE_INFO.get(template_name)
    if not info:
        return {"error": f"Unknown template: {template_name}"}

    template_path = TEMPLATE_DIR / info["file"]
    if not template_path.exists():
        return {"error": f"Template not found: {template_path}"}

    md_text = template_path.read_text(encoding="utf-8")

    # Filter code blocks by NOS
    nos_map: dict[str, str | None] = {
        "sros": "md-cli",
        "srlinux": "bash",
        "both": None,
    }
    lang = nos_map.get(nos)
    all_blocks = extract_code_blocks(md_text, lang)

    # Separate by language
    sros_blocks = extract_code_blocks(md_text, "md-cli")
    srl_blocks = extract_code_blocks(md_text, "bash")

    # Generate output per NOS
    result: dict[str, Any] = {
        "template": template_name,
        "instances": len(var_rows),
        "sros": [],
        "srlinux": [],
        "rollback_sros": [],
        "rollback_srlinux": [],
        "warnings": [],
        "missing_vars": [],
    }

    for i, var_set in enumerate(var_rows):
        instance_label = f"instance_{i}"
        if template_name == "bgp-customer-peering":
            instance_label = f"bgp_peer_{var_set.get('neighbor_ip', i)}"
        elif template_name == "vprn-customer":
            instance_label = f"vprn_{var_set.get('vprn_name', i)}"

        # Check for missing required vars
        missing = [v for v in info["required_vars"] if not var_set.get(v)]
        if missing:
            result["warnings"].append(f"{instance_label}: missing {missing}")
            result["missing_vars"].extend(missing)

        # Optional vars that can be silently dropped if missing
        optional_vars: set[str] = {
            "import_policy", "export_policy", "password",
            "vrf_import", "vrf_export",
            "port_speed", "min_links", "lacp_timeout",
        }

        # Fill SROS (MD-CLI) blocks
        sros_out = ""
        for block in sros_blocks:
            filled = fill_template(block["code"], var_set, optional_vars)
            sros_out += filled + "\n\n"

        # Fill SRL (bash) blocks
        srl_out = ""
        for block in srl_blocks:
            filled = fill_template(block["code"], var_set, optional_vars)
            srl_out += filled + "\n\n"

        if nos in ("sros", "both"):
            result["sros"].append({
                "name": instance_label,
                "config": sros_out.strip(),
            })

        if nos in ("srlinux", "both"):
            result["srlinux"].append({
                "name": instance_label,
                "config": srl_out.strip(),
            })

        # Generate rollback if requested
        if with_rollback:
            rollback_sros = generate_rollback(sros_out, "sros", var_set)
            rollback_srl = generate_rollback(srl_out, "srlinux", var_set)
            if rollback_sros and nos in ("sros", "both"):
                result["rollback_sros"].append({
                    "name": instance_label,
                    "config": rollback_sros,
                })
            if rollback_srl and nos in ("srlinux", "both"):
                result["rollback_srlinux"].append({
                    "name": instance_label,
                    "config": rollback_srl,
                })

    return result


def generate_rollback(config: str, nos: str, variables: dict[str, Any]) -> str:
    """
    Generate rollback by toggling 'no' / 'delete' on entity-level lines
    (neighbor, interface, etc.) and skipping structural keywords.
    """
    if not config.strip():
        return ""

    lines = config.strip().splitlines()
    rolled: list[str] = []

    # Entity keywords that can be negated
    ENTITY_KEYWORDS = ("neighbor", "interface", "bgp", "group",
                       "router", "autonomous-system", "router-id",
                       "network-instance", "protocols")

    if nos == "sros":
        rolled.append("# ROLLBACK — review before applying")
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped in ("exit", "commit", "edit-config"):
                continue
            if any(stripped.startswith(kw) for kw in ENTITY_KEYWORDS):
                if not stripped.startswith("no "):
                    rolled.append(f"no {line}")
            elif stripped.startswith("no "):
                rolled.append(line.replace("no ", "", 1))
        rolled.append("commit")
        rolled.append("# verify: show router bgp summary, show router route-table")

    elif nos == "srlinux":
        rolled.append("# ROLLBACK — review before applying")
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped in ("enter candidate private", "commit now"):
                continue
            if stripped.startswith("set /"):
                # Only roll back entity-level set commands
                if any(kw in stripped for kw in ENTITY_KEYWORDS):
                    rolled.append(stripped.replace("set /", "delete /", 1))
        rolled.append("commit now")
        rolled.append("# verify with 'info from state'")

    return "\n".join(rolled)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(
        description="Generate config from IP Plan + MOP-T variables",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("vars_file", metavar="VARS.json",
                    nargs="?",
                    help="JSON file with variables (or stdin)")
    ap.add_argument("--template", "-t",
                    choices=list(TEMPLATE_INFO.keys()) + ["auto"],
                    default="auto",
                    help="Template to use (default: auto-detect)")
    ap.add_argument("--nos", choices=("sros", "srlinux", "both"),
                    default="both")
    ap.add_argument("--rollback", "-r", action="store_true",
                    help="Generate rollback config")
    ap.add_argument("--output-dir", "-o", default=None,
                    help="Write output files to directory")
    ap.add_argument("--pretty", "-p", action="store_true",
                    help="Pretty-print JSON output")
    ap.add_argument("--list-templates", action="store_true",
                    help="List available templates and exit")
    ap.add_argument("--mopt", "-m", default=None,
                    help="MOP-T parsed JSON (merge with IP Plan)")

    args = ap.parse_args()

    if args.list_templates:
        print("Available templates:\n")
        for name, info in TEMPLATE_INFO.items():
            reqs = ", ".join(info["required_vars"])
            print(f"  {name:25s}  {info['description']}")
            print(f"  {'':25s}  requires: {reqs}")
            print()
        sys.exit(0)

    # Read vars
    if args.vars_file:
        vars_path = Path(args.vars_file)
        vars_data: Any = json.loads(vars_path.read_text())
    else:
        vars_data = json.loads(sys.stdin.read())

    # Read optional MOP-T
    mopt_data = None
    if args.mopt:
        mopt_path = Path(args.mopt)
        mopt_data = json.loads(mopt_path.read_text())

    # Auto-detect template
    template_name = args.template
    if template_name == "auto":
        flat = extract_flat_vars(vars_data if isinstance(vars_data, dict) else {})
        for tname, info in TEMPLATE_INFO.items():
            if any(k in flat for k in info["auto_keys"]):
                template_name = tname
                break
        if template_name == "auto":
            # Check for BGP peers as default
            if isinstance(vars_data, dict) and vars_data.get("bgp_peers"):
                template_name = "bgp-customer-peering"
            elif isinstance(vars_data, dict) and vars_data.get("interfaces"):
                # Check if any interface has a VRF
                for iface in vars_data.get("interfaces", []):
                    if iface.get("vrf") and iface["vrf"] != "Base":
                        template_name = "vprn-customer"
                        break
                if template_name == "auto":
                    template_name = "bgp-customer-peering"
            else:
                template_name = "bgp-customer-peering"

    # Build variable rows
    if isinstance(vars_data, dict):
        var_rows = build_var_table(template_name, vars_data, mopt_data)
    elif isinstance(vars_data, list):
        var_rows = vars_data
    else:
        die("Input must be a JSON object or array")

    if not var_rows:
        msg = f"No variable rows could be built for template '{template_name}'. "
        msg += "Check that the IP Plan has the required data "
        msg += f"(needs: {TEMPLATE_INFO[template_name]['required_vars']})"
        die(msg)

    # Generate
    result = generate_config(template_name, var_rows, args.nos, args.rollback)

    # Output
    if args.output_dir:
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        # Write one file per NOS
        if result.get("sros"):
            combined = "\n".join(
                f"# {inst['name']}\n{inst['config']}"
                for inst in result["sros"]
            )
            (out_dir / f"{template_name}_sros.txt").write_text(combined)
        if result.get("srlinux"):
            combined = "\n".join(
                f"# {inst['name']}\n{inst['config']}"
                for inst in result["srlinux"]
            )
            (out_dir / f"{template_name}_srlinux.txt").write_text(combined)
        if args.rollback:
            for key in ("rollback_sros", "rollback_srlinux"):
                if result.get(key):
                    combined = "\n".join(
                        f"# {inst['name']}\n{inst['config']}"
                        for inst in result[key]
                    )
                    fname = f"{template_name}_{key}.txt"
                    (out_dir / fname).write_text(combined)
        # Also write the full JSON
        (out_dir / f"{template_name}_result.json").write_text(
            json.dumps(result, indent=2, default=str)
        )
        print(f"Output written to {out_dir}/", file=sys.stderr)
    else:
        print(json.dumps(result, indent=2 if args.pretty else None, default=str))


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


if __name__ == "__main__":
    main()
