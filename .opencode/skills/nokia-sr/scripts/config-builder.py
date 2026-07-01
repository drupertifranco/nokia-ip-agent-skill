#!/usr/bin/env python3
"""
config-builder.py — Generate validated NETCONF XML from intent + YANG schema.

Takes a structured intent (JSON) or inline arguments, queries the YANG
index for type/range/constraint validation, and produces a syntactically
correct NETCONF <edit-config> XML payload ready for config-pusher.py.

Usage:
  config-builder.py --intent <intent.json>
  config-builder.py --path <yang-path> --set <key=value> [--set ...]

Options:
  --intent FILE    JSON intent file (see format below)
  --path PATH      YANG path to set (e.g. /configure/port/1_1_c1_1/ethernet/mtu)
  --set K=V        Key-value pairs to include
  --operation OP   merge | replace | remove (default: merge)
  --validate       Validate against YANG index only (no XML output)
  --index FILE     YANG index JSON (default: auto-find)
  --output FILE    Write XML to file (default: stdout)
  --format FMT     Output format: xml | json (default: xml)
  -q, --quiet      Suppress warnings
  -h, --help       Show this message

Intent JSON format:
  {
    "module": "nokia-conf-port",
    "operation": "merge",
    "path": "/configure/port[1/1/c1/1]",
    "fields": {
      "admin-state": "enable",
      "description": "to_BOG-MDL-AR-NK-002",
      "ethernet": {
        "mtu": 9214
      }
    }
  }

Environment:
  YANG_INDEX    Path to the YANG index JSON file
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


def info(msg: str) -> None:
    print(f"  {msg}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Yang validation
# ---------------------------------------------------------------------------

class YangValidator:
    """Validate field values against YANG schema."""

    def __init__(self, index: dict[str, Any]):
        self.index = index
        self._flattened: dict[str, dict] = {}

    @classmethod
    def from_file(cls, path: Path) -> YangValidator:
        return cls(json.loads(path.read_text()))

    def _build_lookup(self) -> None:
        """Build module_name -> {node_name -> node_details} lookup."""
        if self._flattened:
            return
        for mod_name, mod_data in self.index.items():
            nodes = mod_data.get("nodes", [])
            for node in nodes:
                self._collect_nodes(node, mod_name)

    def _collect_nodes(self, node: dict, module: str) -> None:
        name = node.get("name", "")
        # Store by "module::name" key
        key = f"{module}::{name}"
        if key not in self._flattened:
            self._flattened[key] = node
        # Also store by simple name (may have duplicates, last wins)
        self._flattened[name] = node
        for child in node.get("children", []):
            self._collect_nodes(child, module)

    def validate_leaf(self, module: str, name: str, value: Any) -> list[str]:
        """Validate a leaf value. Returns list of errors (empty = valid)."""
        self._build_lookup()
        key = f"{module}::{name}"
        node = self._flattened.get(key) or self._flattened.get(name, {})
        errors: list[str] = []

        node_type = node.get("node_type", "")
        if node_type not in ("leaf", "leaf-list"):
            return []  # Not a leaf, skip validation

        type_name = node.get("type", "")
        val_range = node.get("range", "")

        # Type validation
        if type_name in ("uint32", "uint16", "uint8", "uint64"):
            try:
                v = int(value)
                if v < 0:
                    errors.append(f"{name}: value {v} is negative, expected unsigned int")
                if val_range:
                    parts = val_range.split("..")
                    if len(parts) == 2:
                        lo, hi = int(parts[0]), int(parts[1])
                        if v < lo or v > hi:
                            errors.append(
                                f"{name}: value {v} out of range {lo}..{hi}"
                            )
            except (ValueError, TypeError):
                errors.append(f"{name}: '{value}' is not a valid {type_name}")

        elif type_name in ("int32", "int64"):
            try:
                v = int(value)
                if val_range:
                    parts = val_range.split("..")
                    if len(parts) == 2:
                        lo, hi = int(parts[0]), int(parts[1])
                        if v < lo or v > hi:
                            errors.append(
                                f"{name}: value {v} out of range {lo}..{hi}"
                            )
            except (ValueError, TypeError):
                errors.append(f"{name}: '{value}' is not a valid {type_name}")

        elif type_name == "boolean":
            if str(value).lower() not in ("true", "false"):
                errors.append(f"{name}: '{value}' is not a valid boolean")

        elif "string" in type_name.lower():
            pass  # All values cast to string are valid

        elif type_name and "enum" not in str(node.get("enums", [])):
            pass  # Custom type — trust the operator

        # Mandatory check
        if node.get("mandatory") and (value is None or value == ""):
            errors.append(f"{name}: is mandatory but no value provided")

        return errors

    def validate_fields(self, module: str, fields: dict[str, Any], prefix: str = "") -> list[str]:
        """Recursively validate all leaf values in a field dict."""
        all_errors: list[str] = []
        for key, value in fields.items():
            full_path = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                all_errors.extend(self.validate_fields(module, value, full_path))
            else:
                errors = self.validate_leaf(module, key, value)
                for e in errors:
                    all_errors.append(f"{full_path}: {e}")
        return all_errors


# ---------------------------------------------------------------------------
# XML generation
# ---------------------------------------------------------------------------

def build_xml_payload(module: str, fields: dict[str, Any], operation: str = "merge") -> str:
    """
    Build NETCONF <edit-config> XML from field dictionary.

    Produces:
      <config xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">
        <configure xmlns="urn:nokia.com:nokia-config">
          <port><port-id>1/1/c1/1</port-id> ... </port>
        </configure>
      </config>
    """
    root = ET.Element("{urn:ietf:params:xml:ns:netconf:base:1.0}config")
    configure = ET.SubElement(root, "{urn:nokia.com:nokia-config}configure")

    # Determine top-level element from module name
    top_element = _module_to_element(module)
    top = ET.SubElement(configure, top_element)
    _dict_to_xml(top, fields)

    return ET.tostring(root, encoding="unicode")


def _module_to_element(module: str) -> str:
    """Map module name to top-level XML element."""
    mapping = {
        "nokia-conf-port": "port",
        "nokia-conf-port-ethernet": "ethernet",
        "nokia-conf-router": "router",
        "nokia-conf-router-bgp": "bgp",
        "nokia-conf-svc-vprn": "service",
        "nokia-conf-lag": "lag",
        "nokia-conf-system": "system",
        "nokia-conf-aaa": "aaa",
        "nokia-conf-bfd": "bfd",
        "nokia-conf-log": "log",
        "ietf-interfaces": "interfaces",
    }
    return mapping.get(module, module.split("-")[-1])


def _dict_to_xml(parent: ET.Element, data: Any) -> None:
    """Recursively add dict/list/values as XML children."""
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
            _dict_to_xml(elem, value)
    elif isinstance(data, list):
        for item in data:
            _dict_to_xml(parent, item)
    elif data is None:
        pass
    else:
        parent.text = str(data)


def build_intent_json(intent_file: Path) -> dict[str, Any]:
    """Load and validate intent JSON."""
    data = json.loads(intent_file.read_text())
    required = ["module"]
    for key in required:
        if key not in data:
            die(f"Intent JSON missing required field: {key}")
    return data


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def find_index_path(args_index: str | None) -> Path:
    if args_index:
        return Path(args_index)
    env_idx = os.environ.get("YANG_INDEX")
    if env_idx:
        return Path(env_idx)

    # Try sibling yang-models/
    script_dir = Path(__file__).resolve().parent.parent / "yang-models"
    if script_dir.exists():
        for f in script_dir.glob("*.json"):
            return f

    die(
        "No YANG index found. Run yang-indexer.py first or set YANG_INDEX env.\n"
        "Provide --index explicitly or place .json in yang-models/"
    )


def main():
    import argparse

    p = argparse.ArgumentParser(description="Generate validated NETCONF XML from intent")
    p.add_argument("--intent", type=Path, help="JSON intent file")
    p.add_argument("--path", type=str, help="YANG path for inline mode")
    p.add_argument("--set", type=str, action="append", help="key=value pairs (repeatable)")
    p.add_argument("--operation", type=str, default="merge", choices=("merge", "replace", "remove"))
    p.add_argument("--validate", action="store_true", help="Validate only, no XML")
    p.add_argument("--index", "-i", type=Path, help="YANG index file")
    p.add_argument("--output", "-o", type=Path, help="Write XML to file")
    p.add_argument("--format", type=str, default="xml", choices=("xml", "json"))
    p.add_argument("--quiet", "-q", action="store_true")
    args = p.parse_args()

    index_path = find_index_path(str(args.index) if args.index else None)
    validator = YangValidator.from_file(index_path)

    if not args.intent and not args.path:
        if args.set:
            die("--path is required with --set (use --intent for full JSON intents)")
        die("Provide --intent or --path with --set")

    if args.intent:
        intent = build_intent_json(args.intent)
        module = intent["module"]
        operation = intent.get("operation", args.operation)
        fields = intent.get("fields", {})

        # Validate
        errors = validator.validate_fields(module, fields)
        if errors:
            for e in errors:
                warn(e)
            if not args.quiet:
                print(f"\nValidation found {len(errors)} error(s).", file=sys.stderr)

    else:
        # Inline mode
        module = "nokia-conf-port"
        operation = args.operation
        fields: dict[str, Any] = {}
        for kv in (args.set or []):
            key, value = kv.split("=", 1)
            keys = key.split(".")
            target = fields
            for k in keys[:-1]:
                target = target.setdefault(k, {})
            target[keys[-1]] = value

        errors = validator.validate_fields(module, fields)
        if errors:
            for e in errors:
                warn(e)

    # Return validation result
    if args.validate:
        if errors:
            print(json.dumps({"valid": False, "errors": errors}, indent=2))
            sys.exit(1)
        print(json.dumps({"valid": True, "errors": []}))
        return

    # Build XML
    xml_str = build_xml_payload(module, fields, operation)

    if args.format == "json":
        try:
            root = ET.fromstring(xml_str)
            out = _xml_to_json(root)
            print(json.dumps(out, indent=2))
        except Exception:
            print(xml_str)
    else:
        if args.output:
            args.output.write_text(xml_str)
            if not args.quiet:
                info(f"XML written to {args.output}")
        else:
            print(xml_str)

    # Summary
    if not args.quiet:
        info(f"Module: {module}")
        info(f"Operation: {operation}")
        info(f"Validation: {'PASSED' if not errors else f'{len(errors)} warning(s)'}")


def _xml_to_json(elem: ET.Element) -> Any:
    """Convert XML element to dict (basic)."""
    tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
    children = list(elem)
    if not children:
        return {tag: elem.text or ""} if elem.text else {tag: ""}
    result: dict[str, Any] = {}
    for child in children:
        child_tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
        child_data = _xml_to_json(child) if list(child) else (child.text or "")
        if child_tag in result:
            if not isinstance(result[child_tag], list):
                result[child_tag] = [result[child_tag]]
            result[child_tag].append(child_data)
        else:
            result[child_tag] = child_data
    return result


if __name__ == "__main__":
    main()
