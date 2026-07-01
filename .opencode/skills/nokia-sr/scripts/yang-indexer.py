#!/usr/bin/env python3
"""
yang-indexer.py — Parse Nokia SR OS YANG modules into a queryable JSON index.

Reads a directory tree of .yang files and extracts every leaf, leaf-list,
container, and list node with its path, type, description, and constraints.
Outputs a flattened JSON index designed for context-efficient LLM queries.

Usage:
  yang-indexer.py <yang-dir> [options]

Options:
  --output FILE     Write index to JSON file (default: stdout)
  --modules LIST    Comma-separated module names to include (default: all)
  -q, --quiet       Suppress progress output
  -h, --help        Show this message

Example:
  yang-indexer.py ~/.cache/nokia-sr/yang/sros/26.3.R3 \\
    --modules nokia-conf-port,nokia-conf-router \\
    --output yang-models/sros-26.3.json
"""

from __future__ import annotations

import json
import re
import sys
from collections import deque
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------------------
# YANG parser (pure regex, no pyang dependency)
# ---------------------------------------------------------------------------

SUB_HEADER = re.compile(r'^\s*(submodule|module)\s+([\w-]+)\s*\{')
BELONGS_TO = re.compile(r'^\s*belongs-to\s+([\w-]+)\s*\{')
PREFIX = re.compile(r'^\s*prefix\s+"([^"]+)"')
GROUPING = re.compile(r'^\s*(grouping)\s+([\w-]+)\s*\{')
CONTAINER = re.compile(r'^\s*(container)\s+([\w-]+)\s*\{')
LIST_DEF = re.compile(r'^\s*(list)\s+([\w-]+)\s*\{')
LEAF = re.compile(r'^\s*(leaf|leaf-list)\s+([\w-]+)\s*\{')
LEAF_TYPE = re.compile(r'^\s*type\s+([\w-]+[:\w-]*)\s*(\{)?')
DESC = re.compile(r'^\s*description\s*"([^"]*)"')
MANDATORY = re.compile(r'^\s*mandatory\s+(true|false)')
DEFAULT_VAL = re.compile(r'^\s*default\s+(.+?);')
RANGE = re.compile(r'^\s*range\s+"([^"]+)"')
KEY = re.compile(r'^\s*key\s+"([^"]+)"')
UNITS = re.compile(r'^\s*units\s+"([^"]+)"')
ENUM_VAL = re.compile(r'^\s*enum\s+"?([^"]+)"?\s*\{?\s*')
ENUM_DESC = re.compile(r'^\s*description\s*"([^"]*)"')

# Regex to strip body of braces (for block detection)
BLOCK_START = re.compile(r'\{')
BLOCK_END = re.compile(r'\}')


class YangNode:
    __slots__ = (
        "name", "node_type", "path", "module", "parent_grouping",
        "type_name", "description", "mandatory",
        "default", "range", "key", "units", "enums", "children",
    )

    def __init__(self, name: str, node_type: str):
        self.name = name
        self.node_type = node_type  # leaf | leaf-list | container | list | grouping
        self.path = ""
        self.module = ""
        self.parent_grouping = ""
        self.type_name = ""
        self.description = ""
        self.mandatory = False
        self.default = ""
        self.range = ""
        self.key = ""
        self.units = ""
        self.enums: list[str] = []
        self.children: list[YangNode] = []

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "name": self.name,
            "node_type": self.node_type,
            "path": self.path,
            "module": self.module,
            "parent_grouping": self.parent_grouping,
            "type": self.type_name,
            "description": self.description,
        }
        if self.mandatory:
            d["mandatory"] = True
        if self.default:
            d["default"] = self.default.strip(";\"' ")
        if self.range:
            d["range"] = self.range
        if self.key:
            d["key"] = self.key
        if self.units:
            d["units"] = self.units
        if self.enums:
            d["enums"] = self.enums
        if self.children:
            d["children"] = [c.to_dict() for c in self.children]
        return d


class YangIndex:
    """Parsed YANG module index."""

    def __init__(self):
        self.nodes: list[YangNode] = []
        self.module_name = ""
        self.belongs_to = ""
        self.prefix = ""
        self.namespace = ""
        self.version = ""
        self.revision = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "_meta": {
                "module": self.module_name or self.belongs_to,
                "prefix": self.prefix,
                "version": self.version or "",
                "revision": self.revision or "",
                "total_nodes": len(self.nodes),
            },
            "nodes": [n.to_dict() for n in self.nodes],
        }


def parse_yang_file(path: Path) -> YangIndex | None:
    """Parse one .yang file into a YangIndex."""
    if not path.suffix.lower().endswith((".yang",)):
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    index = YangIndex()

    # Parse module/submodule metadata
    lines = text.split("\n")
    for line in lines[:30]:
        m = SUB_HEADER.match(line)
        if m:
            index.module_name = m.group(2)
        m = BELONGS_TO.match(line)
        if m:
            index.belongs_to = m.group(1)
        m = PREFIX.match(line)
        if m and not index.prefix:
            index.prefix = m.group(1)

    index.revision = extract_top_level(text, "revision", '"([^"]*)"') or ""

    module = index.module_name or index.belongs_to or path.stem

    # Extract groupings (top-level grouping blocks)
    groupings = extract_groupings(text, module)

    index.nodes = groupings
    return index


def extract_top_level(text: str, keyword: str, value_re: str) -> str:
    """Extract a top-level value like revision date."""
    m = re.search(rf'\b{keyword}\s+{value_re}', text)
    return m.group(1) if m else ""


def extract_groupings(text: str, module: str) -> list[YangNode]:
    """Extract all grouping nodes with their children from YANG text."""
    groupings: list[YangNode] = []
    stack: list[dict] = []
    brace_depth = 0

    lines = text.split("\n")
    for line in lines:
        stripped = line.strip()
        opens = len(BLOCK_START.findall(stripped))
        closes = len(BLOCK_END.findall(stripped))

        # Step 1: Detect grouping (before counting this line's braces)
        gm = GROUPING.match(line)
        if gm and brace_depth == 1:
            g = YangNode(gm.group(2), "grouping")
            g.module = module
            g.path = f"/{module.replace('-', '_')}:{gm.group(2)}"
            stack.append({"node": g, "depth": brace_depth + opens})
            groupings.append(g)
            brace_depth += opens - closes
            continue

        # Step 2: Detect children (containers, lists, leaves) inside grouping
        parent = stack[-1] if stack else None
        if parent:
            for stype, handler in [
                (CONTAINER, _handle_container),
                (LIST_DEF, _handle_list),
                (LEAF, _handle_leaf),
            ]:
                m = stype.match(line)
                if m:
                    name = m.group(2)
                    ntype = m.group(1)
                    node = YangNode(name, ntype)
                    node.module = module
                    parent_grouping = parent["node"].path
                    node.parent_grouping = parent_grouping
                    node.path = f"{parent_grouping}/{name}"
                    _extract_node_meta(text, line, node)
                    handler(node, parent["node"])
                    if ntype in ("container", "list"):
                        new_depth = brace_depth + opens
                        stack.append({"node": node, "depth": new_depth})
                    break

        # Step 3: Update brace depth
        brace_depth += opens - closes

        # Step 4: Pop stack when brace_depth drops below stack entry
        while stack and brace_depth < stack[-1]["depth"]:
            stack.pop()

    return groupings


def _handle_container(node: YangNode, parent: YangNode) -> None:
    parent.children.append(node)


def _handle_list(node: YangNode, parent: YangNode) -> None:
    parent.children.append(node)


def _handle_leaf(node: YangNode, parent: YangNode) -> None:
    parent.children.append(node)


def _extract_node_meta(text: str, start_line: str, node: YangNode) -> None:
    """Extract type, description, etc. by scanning the node's body."""
    # Find the start of this node's block in the text
    idx = text.find(start_line)
    if idx < 0:
        return
    # Scan forward, tracking braces
    body = text[idx:]
    lines = body.split("\n")

    in_type = False
    type_lines: list[str] = []
    brace_count = 0
    enum_vals: list[str] = []

    for line in lines[1:]:
        stripped = line.strip()

        if not in_type:
            m = LEAF_TYPE.match(line)
            if m:
                in_type = True
                node.type_name = m.group(1)
                if m.group(2):  # union/enumeration with brace
                    brace_count = 1
                    type_lines = [line]
                    continue

            m = DESC.match(line)
            if m and not node.description:
                node.description = m.group(1)

            m = MANDATORY.match(line)
            if m:
                node.mandatory = m.group(1) == "true"

            m = DEFAULT_VAL.match(line)
            if m:
                node.default = m.group(1).strip(";\"' ")

            m = UNITS.match(line)
            if m:
                node.units = m.group(1)

            continue

        # Inside type definition
        if in_type:
            m = RANGE.match(line)
            if m:
                node.range = m.group(1)

            m = ENUM_VAL.match(line)
            if m:
                enum_vals.append(m.group(1))

            brace_opens = len(BLOCK_START.findall(stripped))
            brace_closes = len(BLOCK_END.findall(stripped))
            brace_count += brace_opens - brace_closes
            if brace_count <= 0:
                in_type = False
                break

    if enum_vals:
        node.enums = enum_vals


# ---------------------------------------------------------------------------
# Batch indexing
# ---------------------------------------------------------------------------

def index_directory(yang_dir: Path, modules: set[str] | None = None, quiet: bool = False) -> dict[str, Any]:
    """Walk a directory of .yang files and build a unified index."""
    all_modules: dict[str, YangIndex] = {}
    # Filter file list by module name first (fast glob)
    yang_files: list[Path] = []
    for pattern in ("*.yang", "**/*.yang"):
        for fpath in yang_dir.glob(pattern):
            if modules:
                stem = fpath.stem
                if any(m == stem or m in stem for m in modules):
                    yang_files.append(fpath)
            else:
                yang_files.append(fpath)
    # Deduplicate
    yang_files = list(set(yang_files))

    if not quiet:
        print(f"Scanning {len(yang_files)} matching YANG files...", file=sys.stderr)

    for fpath in yang_files:
        index = parse_yang_file(fpath)
        if index and index.nodes:
            key = index.module_name or index.belongs_to or fpath.stem
            if key in all_modules:
                all_modules[key].nodes.extend(index.nodes)
            else:
                all_modules[key] = index

    if not quiet:
        total = sum(len(idx.nodes) for idx in all_modules.values())
        print(f"Indexed {len(all_modules)} modules, {total} nodes.", file=sys.stderr)

    return {k: v.to_dict() for k, v in all_modules.items()}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    p = argparse.ArgumentParser(description="Index Nokia SR OS YANG modules into JSON")
    p.add_argument("yang_dir", type=Path, nargs="?", help="Directory containing .yang files")
    p.add_argument("--output", "-o", type=Path, help="Write index to JSON file")
    p.add_argument("--modules", type=str, help="Comma-separated module names to include")
    p.add_argument("--quiet", "-q", action="store_true")
    p.add_argument("--list-modules", action="store_true", help="List available modules and exit")
    args = p.parse_args()

    yang_dir = args.yang_dir or Path.home() / ".cache" / "nokia-sr" / "yang"
    if not yang_dir.exists():
        die(f"YANG directory not found: {yang_dir}")

    if args.list_modules:
        files = list(yang_dir.rglob("*.yang"))
        for f in sorted(files):
            print(f.stem)
        return

    modules = set(args.modules.split(",")) if args.modules else None
    result = index_directory(yang_dir, modules=modules, quiet=args.quiet)

    json_str = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json_str)
        if not args.quiet:
            print(f"Wrote index to {args.output}", file=sys.stderr)
    else:
        print(json_str)


if __name__ == "__main__":
    main()
