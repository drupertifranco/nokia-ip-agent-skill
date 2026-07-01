#!/usr/bin/env python3
"""
parse-ip-plan.py — Parse IP Plan (Excel/CSV) → structured JSON for config generation.

Reads a Nokia SR IP Plan (.xlsx or .csv) and produces a JSON document with
categorised objects: subnets, loopbacks, interfaces, BGP peers, VLANs.

Auto-detects column meanings from header keywords.  Override with --map.

Usage:
  parse-ip-plan.py <file> [options]

Options:
  --format FORMAT    csv | xlsx (auto-detected from extension)
  --sheet NAME       Sheet name in workbook (default: first sheet)
  --output FILE      Write JSON to FILE instead of stdout
  --map KEY=COL      Override column mapping (repeatable; see Keys below)
  --list-keys        Print recognised column keys and exit
  --pretty           Pretty-print JSON output
  -q, --quiet        Suppress warnings on stderr
  -h, --help         Show this message

Column keys (--map):
  device       Router / device name
  interface    Interface identifier (e.g. "1/1/c1", "ethernet-1/1.0")
  ip           IP address (optionally with prefix, e.g. "10.0.0.1/30")
  prefix       Prefix length (used if ip has no /N)
  vlan         VLAN ID
  description  Interface description
  vrf          VPRN / network-instance name
  asn_local    Local AS number
  asn_remote   Peer / remote AS number
  peer_ip      BGP neighbor IP
  loopback     Loopback / system-interface flag (yes/no or IP)
  subnet       Subnet / network address (for subnet table)
  site         Site / location name

If --map is omitted the script scans headers for Spanish and English keywords.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Auto-detection patterns  —  scored by number of keyword hits per column
# ---------------------------------------------------------------------------

COLUMN_PATTERNS: dict[str, list[str]] = {
    "device": [
        "device", "router", "node", "site", "pe", "ce",
        "nombre", "equipo", "dispositivo", "hostname", "nodo",
        "elemento",
    ],
    "interface": [
        "interface", "port", "puerto", "iface", "interfaz",
        "link", "enlace",
    ],
    "ip": [
        "ip", "address", "direccion", "ip address", "ipaddress",
        "dirección", "ipv4",
    ],
    "prefix": [
        "prefix", "mask", "netmask", "subnet", "cidr",
        "mascara", "prefijo", "longitud",
    ],
    "vlan": [
        "vlan", "vlan id", "tag", "vid", "vlan_id", "vlan-id",
    ],
    "description": [
        "description", "desc", "descripcion", "descripción",
        "comentario", "comment", "remark", "notas",
    ],
    "vrf": [
        "vrf", "vprn", "network-instance", "routing-instance",
        "vrf_name", "service",
    ],
    "asn_local": [
        "local as", "as_local", "localas", "my as", "asn local",
        "asn propio", "as local",
    ],
    "asn_remote": [
        "remote as", "as_remote", "remoteas", "peer as",
        "asn remoto", "as vecino", "customer as",
    ],
    "peer_ip": [
        "peer ip", "neighbor", "neighbour", "bgp peer",
        "remote ip", "ip remota", "ip vecino",
    ],
    "loopback": [
        "loopback", "system", "router-id", "rid",
        "sistema", "loopback0",
    ],
    "subnet": [
        "subnet", "network", "net", "red", "segment",
        "subred", "segmento",
    ],
    "site": [
        "site", "location", "ubicacion", "ubicación", "sede",
        "oficina", "ciudad", "city",
    ],
}


# Additional scoring: regex patterns that get +4 score when matching exactly
HARD_PATTERNS: dict[str, list[re.Pattern]] = {
    "asn_local": [re.compile(r"\blocal.*as\b", re.I),
                  re.compile(r"\bas.*local\b", re.I),
                  re.compile(r"\bown.*as\b", re.I),
                  re.compile(r"\bas.*propio\b", re.I)],
    "asn_remote": [re.compile(r"\bremote.*as\b", re.I),
                   re.compile(r"\bas.*remote\b", re.I),
                   re.compile(r"\bcustomer.*as\b", re.I),
                   re.compile(r"\bpeer.*as\b", re.I),
                   re.compile(r"\bas.*remoto\b", re.I),
                   re.compile(r"\bas.*vecino\b", re.I)],
    "peer_ip": [re.compile(r"\bpeer.*ip\b", re.I),
                re.compile(r"\bneighbo.*ip\b", re.I),
                re.compile(r"\bremote.*ip\b", re.I),
                re.compile(r"\bip.*vecino\b", re.I),
                re.compile(r"\bip.*remota\b", re.I)],
    "loopback": [re.compile(r"\bloopback\d*\b", re.I),
                 re.compile(r"\bsystem\b", re.I),
                 re.compile(r"\brouter.?id\b", re.I)],
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def warn(msg: str, quiet: bool) -> None:
    if not quiet:
        print(f"warning: {msg}", file=sys.stderr)


def parse_prefix(ip_str: str) -> tuple[str, int | None]:
    ip_str = ip_str.strip()
    if "/" in ip_str:
        part, pref = ip_str.rsplit("/", 1)
        try:
            return part.strip(), int(pref)
        except ValueError:
            return ip_str, None
    return ip_str, None


def infer_prefix_from_mask(mask: str) -> int | None:
    m = re.match(r"^\d{1,3}(\.\d{1,3}){3}$", mask)
    if not m:
        return None
    binary = "".join(
        f"{int(o):08b}" for o in mask.split(".")
    )
    if len(binary) != 32:
        return None
    ones = binary.count("1")
    if binary != "1" * ones + "0" * (32 - ones):
        return None
    return ones


def ip_sort_key(ip_str: str) -> tuple:
    parts = ip_str.strip().split(".")
    try:
        return tuple(int(p) for p in parts[:4])
    except ValueError:
        return (0, 0, 0, 0)


# ---------------------------------------------------------------------------
# Column classifier
# ---------------------------------------------------------------------------

def classify_headers(headers: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    assigned: set[str] = set()

    hdr_lower = [h.lower().strip() for h in headers]

    # Score each column for each key
    scores: list[list[tuple[str, int]]] = []
    for col_idx, hdr in enumerate(headers):
        hl = hdr_lower[col_idx]
        hdr_orig = headers[col_idx]
        col_scores: list[tuple[str, int]] = []
        for key, patterns in COLUMN_PATTERNS.items():
            score = 0
            for p in patterns:
                if p in hl or hl in p:
                    score += 1
                # Also match word-boundary
                if re.search(r"\b" + re.escape(p) + r"\b", hl):
                    score += 2
            if score > 0:
                col_scores.append((key, score))
        # Bonus from hard patterns
        for key, hpatterns in HARD_PATTERNS.items():
            for hp in hpatterns:
                if hp.search(hdr_orig):
                    found = False
                    for ks, _ in col_scores:
                        if ks == key:
                            found = True
                            break
                    if found:
                        col_scores = [(k, s + 4) if k == key else (k, s) for k, s in col_scores]
                    else:
                        col_scores.append((key, 4))
        col_scores.sort(key=lambda x: -x[1])
        scores.append(col_scores)

    # Greedy assignment: assign highest-scored column to each key
    used_cols: set[int] = set()
    # Sort columns by their top score descending
    order = sorted(
        range(len(headers)),
        key=lambda i: scores[i][0][1] if scores[i] else 0,
        reverse=True,
    )
    for col_idx in order:
        if not scores[col_idx]:
            continue
        for key, _ in scores[col_idx]:
            if key not in assigned:
                assigned.add(key)
                used_cols.add(col_idx)
                mapping[key] = headers[col_idx]
                break

    return mapping


# ---------------------------------------------------------------------------
# Row classifiers
# ---------------------------------------------------------------------------

def classify_row(row: dict[str, str], mapping: dict[str, str]) -> dict:
    def val(key: str) -> str:
        col = mapping.get(key)
        if col is None:
            return ""
        return row.get(col, "").strip()

    ip_raw = val("ip")
    ip_part, pref = parse_prefix(ip_raw)

    # If no prefix from IP, try prefix column; fallback to mask inference
    if pref is None:
        pref_raw = val("prefix")
        if pref_raw:
            try:
                pref = int(pref_raw)
            except ValueError:
                pref = infer_prefix_from_mask(pref_raw)

    vlan_raw = val("vlan")
    vlan = int(vlan_raw) if vlan_raw.isdigit() else None

    asn_loc_raw = val("asn_local")
    asn_rem_raw = val("asn_remote")
    asn_local = int(asn_loc_raw) if asn_loc_raw.isdigit() else None
    asn_remote = int(asn_rem_raw) if asn_rem_raw.isdigit() else None

    iface = val("interface").lower()
    loopback_raw = val("loopback").lower()
    is_loopback = (
        loopback_raw in ("yes", "y", "true", "si", "s", "x")
        or "loopback" in loopback_raw
        or "loopback" in iface
        or iface in ("system", "lo", "lo0", "loopback0")
    )

    return {
        "device": val("device"),
        "site": val("site"),
        "interface": val("interface"),
        "ip": ip_part,
        "prefix": pref,
        "ip_cidr": f"{ip_part}/{pref}" if ip_part and pref else ip_raw,
        "vlan": vlan,
        "description": val("description"),
        "vrf": val("vrf"),
        "asn_local": asn_local,
        "asn_remote": asn_remote,
        "peer_ip": val("peer_ip"),
        "is_loopback": is_loopback,
        "subnet": val("subnet"),
    }


# ---------------------------------------------------------------------------
# Categorisation
# ---------------------------------------------------------------------------

def categorise(rows: list[dict]) -> dict:
    subnets: list[dict] = []
    loopbacks: list[dict] = []
    interfaces: list[dict] = []
    bgp_peers: list[dict] = []
    vlans: list[dict] = []
    unknown: list[dict] = []

    seen_subnets: set[str] = set()
    seen_vlans: set[int] = set()

    for r in rows:
        if r.get("subnet"):
            net_key = r["subnet"]
            if net_key not in seen_subnets:
                seen_subnets.add(net_key)
                subnets.append({
                    "name": r.get("description") or net_key,
                    "network": net_key,
                    "prefix": r.get("prefix"),
                    "vlan": r.get("vlan"),
                    "site": r.get("site"),
                })

        if r.get("vlan") is not None and r["vlan"] not in seen_vlans:
            seen_vlans.add(r["vlan"])
            vlans.append({
                "vlan_id": r["vlan"],
                "name": r.get("description") or f"VLAN-{r['vlan']}",
                "subnet": r.get("ip_cidr") or "",
                "site": r.get("site"),
            })

        is_bgp = r.get("peer_ip") and (r.get("asn_local") or r.get("asn_remote"))
        is_lo = r.get("is_loopback") or (
            r.get("interface") and "loopback" in r["interface"].lower()
        )

        if is_lo:
            loopbacks.append({
                "device": r.get("device") or "",
                "interface": r.get("interface") or "",
                "address": r.get("ip_cidr") or r.get("ip") or "",
                "vrf": r.get("vrf") or "Base",
            })
        elif is_bgp:
            bgp_peers.append({
                "device": r.get("device") or "",
                "peer_ip": r["peer_ip"],
                "local_as": r.get("asn_local"),
                "remote_as": r.get("asn_remote"),
                "interface": r.get("interface") or "",
                "description": r.get("description") or "",
                "vrf": r.get("vrf") or "Base",
            })
            if r.get("ip") or r.get("interface"):
                interfaces.append({
                    "device": r.get("device") or "",
                    "interface": r.get("interface") or "",
                    "ip": r.get("ip_cidr") or r.get("ip") or "",
                    "vlan": r.get("vlan"),
                    "description": r.get("description") or "",
                    "vrf": r.get("vrf") or "Base",
                    "peer_ip": r.get("peer_ip") or "",
                })
        elif r.get("ip") or r.get("interface"):
            interfaces.append({
                "device": r.get("device") or "",
                "interface": r.get("interface") or "",
                "ip": r.get("ip_cidr") or r.get("ip") or "",
                "vlan": r.get("vlan"),
                "description": r.get("description") or "",
                "vrf": r.get("vrf") or "Base",
                "peer_ip": r.get("peer_ip") or "",
            })
        else:
            unknown.append(r)

    return {
        "subnets": subnets,
        "loopbacks": loopbacks,
        "interfaces": interfaces,
        "bgp_peers": bgp_peers,
        "vlans": vlans,
        "_unknown": unknown,
    }


# ---------------------------------------------------------------------------
# CSV reader
# ---------------------------------------------------------------------------

def read_csv(path: Path, delimiter: str = ",") -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
        f.seek(0)
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        reader = csv.DictReader(f, dialect=dialect)
        rows: list[dict] = []
        for r in reader:
            rows.append({k.strip(): v.strip() for k, v in r.items() if k})
        if reader.fieldnames and len(reader.fieldnames) == 1:
            warn("Only one column detected; check delimiter", quiet=False)
        return rows


# ---------------------------------------------------------------------------
# XLSX reader
# ---------------------------------------------------------------------------

def read_xlsx(path: Path, sheet_name: str | None) -> list[dict]:
    try:
        import openpyxl
    except ImportError:
        die("openpyxl is not installed. Run: pip install openpyxl")

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    if sheet_name:
        if sheet_name not in wb.sheetnames:
            die(f"Sheet {sheet_name!r} not found. Available: {wb.sheetnames}")
        ws = wb[sheet_name]
    else:
        ws = wb.active

    rows: list[dict] = []
    headers: list[str] = []
    header_found = False

    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if not header_found:
            # Skip blank rows; use first row with any value as header
            if not any(c is not None and str(c).strip() for c in row):
                continue
            # Map non-empty cells to header names, empty to col_N
            headers = [
                str(c).strip() if c is not None and str(c).strip() else f"col_{j}"
                for j, c in enumerate(row)
            ]
            header_found = True
            continue
        if not any(c is not None and str(c).strip() for c in row):
            continue
        rows.append({
            headers[j]: str(v).strip() if v is not None else ""
            for j, v in enumerate(row)
            if j < len(headers)
        })

    wb.close()
    return rows


# ---------------------------------------------------------------------------
# Multi-sheet parser (Verla Colombia format)
# ---------------------------------------------------------------------------

def _find_header_row(ws) -> tuple[int, list[str]]:
    """Find first non-empty row in a sheet and return (index, headers)."""
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        vals = [str(c).strip() if c else "" for c in row]
        if any(v for v in vals):
            return i, vals
    return 0, []


def parse_multi_sheet(path: Path, quiet: bool = False) -> dict:
    """
    Parse a multi-sheet workbook with known sheet names:
      - ENLACES:    link connectivity matrix (device A / port A / device B / port B)
      - ENRUTAMIENTO:  system IPs, management IPs per device
      - GESTIÓN:    out-of-band management
      - BNG-CGNAT:  OLT subscriber info (VLANs, private/public segments)
    Merges all into the standard JSON format.
    """
    try:
        import openpyxl
    except ImportError:
        die("openpyxl is not installed. Run: pip install openpyxl")

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheet_names = [s.lower() for s in wb.sheetnames]

    result: dict = {
        "loopbacks": [],
        "interfaces": [],
        "bgp_peers": [],
        "vlans": [],
        "subnets": [],
        "_meta": {
            "source": str(path.resolve()),
            "mode": "multi-sheet",
            "sheets": wb.sheetnames,
        },
    }

    # --- ENRUTAMIENTO: loopbacks / system IPs ---
    if "enrutamiento" in sheet_names:
        ws = wb[wb.sheetnames[sheet_names.index("enrutamiento")]]
        _, headers = _find_header_row(ws)
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            vals = [str(c).strip() if c else "" for c in row]
            if not any(v for v in vals):
                continue
            # Header row has: NOMBRE, IP DE SISTEMA, IP DE GESTION GRT, IP DE GESTION VPRN
            if "nombre" in vals[2].lower() and "sistema" in vals[3].lower():
                continue
            device = vals[2] if len(vals) > 2 else ""
            sys_ip = vals[3] if len(vals) > 3 else ""
            mgmt_grt = vals[4] if len(vals) > 4 else ""
            mgmt_vprn = vals[5] if len(vals) > 5 else ""

            # Filter out placeholder/parameter rows
            if not device or device.upper() in (
                "ROUTER A", "ROUTER B", "PARAMETRO", "VALOR", "N/A",
                "ROUTER 7750 SR-1", "ROUTER 7250 IXR-E2",
            ):
                continue
            if device and not re.match(r'^[\w-]+$', device):
                continue
            # Only accept valid IPs
            def _valid_ip(val: str) -> bool:
                return bool(re.match(
                    r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}', val
                ))

            # Skip row if it looks like a new section heading
            if any(kw in device.upper() for kw in ("ENLACES", "PEERING", "PARAMETRO", "EQUIPOS")):
                continue

            has_valid = any(_valid_ip(v) for v in (sys_ip, mgmt_grt, mgmt_vprn))
            if not has_valid:
                continue

            if device and sys_ip and _valid_ip(sys_ip):
                if "/" not in sys_ip:
                    sys_ip = sys_ip + "/32"
                result["loopbacks"].append({
                    "device": device,
                    "interface": "system",
                    "address": sys_ip,
                    "vrf": "Base",
                })
            if device and mgmt_grt and _valid_ip(mgmt_grt) and _valid_ip(sys_ip):
                if "/" not in mgmt_grt:
                    mgmt_grt = mgmt_grt + "/32"
                result["interfaces"].append({
                    "device": device,
                    "interface": "mgmt-grt",
                    "ip": mgmt_grt,
                    "vlan": None,
                    "description": f"Management GRT {device}",
                    "vrf": "Base",
                    "peer_ip": "",
                })
            if device and mgmt_vprn and _valid_ip(mgmt_vprn) and _valid_ip(sys_ip):
                if "/" not in mgmt_vprn:
                    mgmt_vprn = mgmt_vprn + "/32"
                result["interfaces"].append({
                    "device": device,
                    "interface": "mgmt-vprn",
                    "ip": mgmt_vprn,
                    "vlan": None,
                    "description": f"Management VPRN {device}",
                    "vrf": "Base",
                    "peer_ip": "",
                })

    # --- GESTIÓN: OOB IPs ---
    if "gestión" in sheet_names or "gestion" in sheet_names:
        idx = sheet_names.index("gestión") if "gestión" in sheet_names else sheet_names.index("gestion")
        ws = wb[wb.sheetnames[idx]]
        _, headers = _find_header_row(ws)
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            vals = [str(c).strip() if c else "" for c in row]
            if not any(v for v in vals):
                continue
            if "funcion" in vals[2].lower() or "función" in vals[2].lower():
                continue
            if len(vals) < 5:
                continue
            device = vals[3] if len(vals) > 3 and vals[3] else ""
            oob_ip = vals[6] if len(vals) > 6 and vals[6] else ""
            subnet = vals[7] if len(vals) > 7 and vals[7] else ""
            vlan = vals[8] if len(vals) > 8 and vals[8] else ""

            if device and oob_ip and oob_ip not in ("N/A", ""):
                result["interfaces"].append({
                    "device": device,
                    "interface": "oob",
                    "ip": oob_ip,
                    "vlan": int(vlan) if vlan.isdigit() else None,
                    "description": f"OOB Management {device}",
                    "vrf": "Base",
                    "peer_ip": "",
                })
            if subnet and subnet not in ("N/A", ""):
                result["subnets"].append({
                    "name": f"OOB-MGMT",
                    "network": subnet,
                    "prefix": None,
                    "vlan": int(vlan) if vlan.isdigit() else None,
                    "site": "",
                })

    # --- ENLACES: connectivity matrix ---
    if "enlaces" in sheet_names:
        ws = wb[wb.sheetnames[sheet_names.index("enlaces")]]
        _, headers = _find_header_row(ws)
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            vals = [str(c).strip() if c else "" for c in row]
            if not any(v for v in vals):
                continue
            if "equipo a" in vals[2].lower():
                continue
            if len(vals) < 8:
                continue
            dev_a = vals[2]
            speed = vals[3]
            port_a = vals[4]
            desc_a = vals[5]
            dev_b = vals[6]
            port_b = vals[7]
            desc_b = vals[8] if len(vals) > 8 else ""

            skip_devs = {"N/A", "ROUTER A", "ROUTER B", "ESA-1", "CIRION", "FIREWALL", "PIT-COLOMBIA", "TBD"}
            if dev_a in skip_devs or dev_b in skip_devs:
                continue
            if not re.match(r'^[\w-]+$', dev_a) or not re.match(r'^[\w-]+$', dev_b):
                if dev_a not in ("ESA-1",) and dev_b not in ("ESA-1",):
                    continue
            # Skip placeholder/physical-mgmt ports
            if port_a.upper() in ("MGMT", "N/A") or port_b.upper() in ("MGMT", "N/A"):
                continue

            if dev_a and port_a:
                result["interfaces"].append({
                    "device": dev_a,
                    "interface": port_a,
                    "ip": "",
                    "vlan": None,
                    "description": desc_a or f"to_{dev_b}",
                    "vrf": "Base",
                    "peer_ip": "",
                })
            if dev_b and port_b:
                result["interfaces"].append({
                    "device": dev_b,
                    "interface": port_b,
                    "ip": "",
                    "vlan": None,
                    "description": desc_b or f"to_{dev_a}",
                    "vrf": "Base",
                    "peer_ip": "",
                })

    # --- BNG-CGNAT: subscriber VLANs and subnets ---
    if "bng-cgnat" in sheet_names:
        ws = wb[wb.sheetnames[sheet_names.index("bng-cgnat")]]
        _, headers = _find_header_row(ws)
        seen_vlans: set[int] = set()
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            vals = [str(c).strip() if c else "" for c in row]
            if not any(v for v in vals):
                continue
            if "nombre de olt" in vals[2].lower():
                continue
            if len(vals) < 9:
                continue
            olt = vals[2]
            site = vals[3]
            vlan_str = vals[4]
            subscriber_type = vals[5]
            quantity = vals[6]
            private_seg = vals[7]
            public_seg = vals[8]
            comment = vals[9] if len(vals) > 9 else ""
            ipv6_pool = vals[10] if len(vals) > 10 else ""
            ipv6_prefix = vals[11] if len(vals) > 11 else ""

            # VLAN
            if vlan_str.isdigit():
                vlan_id = int(vlan_str)
                if vlan_id not in seen_vlans:
                    seen_vlans.add(vlan_id)
                    result["vlans"].append({
                        "vlan_id": vlan_id,
                        "name": f"BNG-{olt}-{subscriber_type}",
                        "subnet": private_seg or "",
                        "site": site,
                    })

            # Private segment as subnet
            if private_seg and private_seg not in ("N/A", ""):
                net_name = f"PRIV-{olt}-{subscriber_type}" if subscriber_type else f"PRIV-{olt}"
                parts = private_seg.split("/")
                result["subnets"].append({
                    "name": net_name,
                    "network": parts[0] if parts else private_seg,
                    "prefix": int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None,
                    "vlan": int(vlan_str) if vlan_str.isdigit() else None,
                    "site": site,
                })

            # Public segment as subnet
            if public_seg and public_seg not in ("N/A", ""):
                net_name = f"PUB-{olt}-{subscriber_type}" if subscriber_type else f"PUB-{olt}"
                parts = public_seg.split("/")
                result["subnets"].append({
                    "name": net_name,
                    "network": parts[0] if parts else public_seg,
                    "prefix": int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None,
                    "vlan": int(vlan_str) if vlan_str.isdigit() else None,
                    "site": site,
                })

    wb.close()

    # Update meta counts
    result["_meta"]["loopbacks"] = len(result["loopbacks"])
    result["_meta"]["interfaces"] = len(result["interfaces"])
    result["_meta"]["bgp_peers"] = len(result["bgp_peers"])
    result["_meta"]["vlans"] = len(result["vlans"])
    result["_meta"]["subnets"] = len(result["subnets"])

    return result


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(
        description="Parse IP Plan (Excel/CSV) → structured JSON",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("file", metavar="FILE", help="IP Plan file (.csv or .xlsx)")
    ap.add_argument("--multi-sheet", action="store_true",
                    help="Parse multi-sheet workbook (ENLACES, ENRUTAMIENTO, GESTIÓN, BNG-CGNAT)")
    ap.add_argument("--format", choices=("csv", "xlsx"), default=None)
    ap.add_argument("--sheet", default=None, help="Sheet name (xlsx only)")
    ap.add_argument("--output", "-o", default=None, help="Output JSON file")
    ap.add_argument("--map", "-m", action="append", default=[], dest="maps",
                    help="Column mapping KEY=COLUMN_NAME")
    ap.add_argument("--list-keys", action="store_true", help="Print recognised keys")
    ap.add_argument("--pretty", "-p", action="store_true", help="Pretty-print JSON")
    ap.add_argument("--quiet", "-q", action="store_true", help="Suppress warnings")

    args = ap.parse_args()

    if args.list_keys:
        print("Recognised column keys:\n")
        for key, patterns in COLUMN_PATTERNS.items():
            print(f"  {key:15s}  {', '.join(patterns)}")
        sys.exit(0)

    path = Path(args.file)
    if not path.exists():
        die(f"File not found: {path}")

    fmt = args.format or path.suffix.lower().lstrip(".")
    if fmt not in ("csv", "xlsx"):
        die(f"Unsupported format: .{fmt} (use .csv or .xlsx)")

    # Multi-sheet mode
    if args.multi_sheet:
        if fmt != "xlsx":
            die("--multi-sheet requires .xlsx format")
        result = parse_multi_sheet(path, quiet=args.quiet)
        # Emit
        json_str = json.dumps(
            result,
            indent=2 if args.pretty else None,
            default=str,
        )
        if args.output:
            Path(args.output).write_text(json_str)
        else:
            print(json_str)
        return

    # Read raw rows
    if fmt == "csv":
        raw = read_csv(path)
    else:
        raw = read_xlsx(path, args.sheet)

    if not raw:
        die("No data rows found")

    headers = list(raw[0].keys())

    # Build mapping
    explicit_map: dict[str, str] = {}
    for m in args.maps:
        if "=" not in m:
            warn(f"Ignoring --map {m!r} (expected KEY=COL)", quiet=args.quiet)
            continue
        key, col = m.split("=", 1)
        explicit_map[key.strip()] = col.strip()

    auto_map = classify_headers(headers) if not explicit_map else {}
    mapping = explicit_map or auto_map

    if not mapping:
        die(
            "Could not auto-detect column mapping.\n"
            f"Detected headers: {headers}\n"
            "Use --map to specify, e.g.: --map device=Router --map ip=Address"
        )

    if not args.quiet:
        print(f"Column mapping: {json.dumps(mapping, indent=2)}", file=sys.stderr)

    # Classify rows
    classified = [classify_row(r, mapping) for r in raw]

    # Categorise
    result = categorise(classified)

    # Add metadata
    result["_meta"] = {
        "source": str(path.resolve()),
        "sheet": args.sheet if fmt == "xlsx" else None,
        "rows": len(raw),
        "interfaces": len(result["interfaces"]),
        "loopbacks": len(result["loopbacks"]),
        "bgp_peers": len(result["bgp_peers"]),
        "vlans": len(result["vlans"]),
        "subnets": len(result["subnets"]),
        "column_mapping": mapping,
    }

    # Emit
    json_str = json.dumps(
        result,
        indent=2 if args.pretty else None,
        default=str,
    )
    if args.output:
        Path(args.output).write_text(json_str)
    else:
        print(json_str)


if __name__ == "__main__":
    main()
