#!/usr/bin/env python3
"""
yang-reader.py — Query a YANG module index by path, returning minimal sub-tree.

Designed to return only the relevant nodes for a given XPath-like query,
keeping LLM context consumption minimal (~200 tokens per query).

Usage:
  yang-reader.py <query> [options]

  query       XPath-like path or node/module name to look up
              Examples:
                /nokia_conf_port_ethernet:conf-port-ethernet/ethernet/mtu
                mtu
                port-ethernet

Options:
  --index FILE     YANG index JSON (from yang-indexer.py)
                   Default: looks in YANG_INDEX env, then ~/.cache/nokia-sr/yang/index.json
  --module MODULE  Filter to specific module
  --flat           Return flat list instead of tree
  --full           Include full tree (all descendants), not just direct children
  --format FMT     Output format: json | text (default: json)
  --list-modules   List all modules in the index
  -q, --quiet      Suppress info messages
  -h, --help       Show this message

Environment:
  YANG_INDEX       Path to the YANG index JSON file
  NOKIA_SR_YANG_DIR Default YANG cache directory
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def info(msg: str, quiet: bool) -> None:
    if not quiet:
        print(msg, file=sys.stderr)


# ---------------------------------------------------------------------------
# Query engine
# ---------------------------------------------------------------------------

class YangQuery:
    """Query a YANG index."""

    def __init__(self, index: dict[str, Any]):
        self.index = index
        self._flat: list[dict] = []
        self._flat_built = False

    @classmethod
    def from_file(cls, path: Path) -> YangQuery:
        return cls(json.loads(path.read_text()))

    def list_modules(self) -> list[str]:
        return sorted(self.index.keys())

    def _build_flat(self) -> None:
        """Flatten all nodes into a searchable list."""
        if self._flat_built:
            return
        for mod_name, mod_data in self.index.items():
            for node in mod_data.get("nodes", []):
                self._flatten(node, mod_name)
        self._flat_built = True

    def _flatten(self, node: dict, module: str) -> None:
        flat = dict(node)
        flat["module"] = module
        self._flat.append(flat)
        for child in node.get("children", []):
            self._flatten(child, module)

    def search(self, query: str) -> list[dict]:
        """Search by path, name, or partial match. Returns matching nodes."""
        self._build_flat()
        results: list[dict] = []
        q_lower = query.lower().replace("-", "")

        for node in self._flat:
            path = node.get("path", "").lower().replace("-", "")
            name = node.get("name", "").lower().replace("-", "")
            module = node.get("module", "").lower().replace("-", "")
            desc = node.get("description", "").lower()

            # Exact path match
            if query == node.get("path", ""):
                results.append(node)
                continue

            # Exact name match
            if query.lower() == node.get("name", "").lower():
                results.append(node)
                continue

            # Prefix match in path
            if path.startswith(q_lower):
                results.append(node)
                continue

            # Substring match in name or description
            if q_lower in name or q_lower in desc or q_lower in module:
                results.append(node)
                continue

        return results

    def get_subtree(self, query: str, full: bool = False) -> list[dict]:
        """Get node + direct children (or full subtree)."""
        direct = self.search(query)
        if not direct:
            return []

        result = []
        seen_paths = set()
        for node in direct:
            path = node.get("path", "")
            if path in seen_paths:
                continue
            seen_paths.add(path)
            result.append(node)

        # If full mode, include all descendants
        if full:
            self._build_flat()
            base_path = direct[0].get("path", "")
            for node in self._flat:
                path = node.get("path", "")
                if path.startswith(base_path + "/") and path not in seen_paths:
                    seen_paths.add(path)
                    result.append(node)

        return result

    def get_children(self, parent_path: str) -> list[dict]:
        """Get direct children of a node."""
        self._build_flat()
        children = []
        for node in self._flat:
            parent_grouping = node.get("parent_grouping", "")
            if parent_grouping == parent_path:
                children.append(node)
        return children

    def to_text(self, nodes: list[dict]) -> str:
        """Format nodes as readable text for LLM consumption."""
        lines = []
        for node in nodes:
            lines.append(self._node_text(node))
        return "\n\n".join(lines)

    def _node_text(self, node: dict) -> str:
        parts = [f"Node: {node.get('node_type', '')} {node.get('name', '')}"]
        if node.get("path"):
            parts.append(f"Path: {node.get('path')}")
        if node.get("module"):
            parts.append(f"Module: {node.get('module')}")
        if node.get("description"):
            parts.append(f"Description: {node.get('description')}")
        if node.get("type"):
            parts.append(f"Type: {node.get('type')}")
        if node.get("mandatory"):
            parts.append(f"Mandatory: true")
        if node.get("default"):
            parts.append(f"Default: {node.get('default')}")
        if node.get("range"):
            parts.append(f"Range: {node.get('range')}")
        if node.get("key"):
            parts.append(f"Key: {node.get('key')}")
        if node.get("units"):
            parts.append(f"Units: {node.get('units')}")
        if node.get("enums"):
            parts.append(f"Enums: {node.get('enums')}")
        if node.get("children"):
            child_types = [c.get("name", "") for c in node["children"]]
            parts.append(f"Children: {', '.join(child_types)}")
        return "\n".join(parts)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def find_index_path(args_index: str | None) -> Path:
    """Resolve index file path from args, env, or default cache locations."""
    if args_index:
        return Path(args_index)

    env_idx = os.environ.get("YANG_INDEX")
    if env_idx:
        return Path(env_idx)

    cache_dir = os.environ.get(
        "NOKIA_SR_YANG_DIR",
        os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "nokia-sr/yang"),
    )

    default = Path(cache_dir) / "index.json"
    if default.exists():
        return default

    # Try auto-find latest index in cache
    for root, dirs, files in os.walk(cache_dir):
        if "index.json" in files:
            return Path(root) / "index.json"

    die(
        "No YANG index found. Run yang-indexer.py first or set YANG_INDEX env.\n"
        f"  Tried: {default}"
    )


def main():
    import argparse

    p = argparse.ArgumentParser(description="Query YANG index by path/name")
    p.add_argument("query", type=str, nargs="?", help="Path or node name to look up")
    p.add_argument("--index", "-i", type=Path, help="YANG index JSON file")
    p.add_argument("--module", "-m", type=str, help="Filter to specific module")
    p.add_argument("--flat", action="store_true", help="Return flat list")
    p.add_argument("--full", "-f", action="store_true", help="Include full subtree")
    p.add_argument("--format", type=str, default="json", choices=("json", "text"))
    p.add_argument("--list-modules", action="store_true", help="List modules in index")
    p.add_argument("--quiet", "-q", action="store_true")
    args = p.parse_args()

    index_path = find_index_path(str(args.index) if args.index else None)

    yq = YangQuery.from_file(index_path)
    info(f"Loaded {len(yq.index)} modules from {index_path}", args.quiet)

    if args.list_modules:
        for m in yq.list_modules():
            print(m)
        return

    if not args.query:
        die("Query is required (use --list-modules to see available modules)")

    results = yq.search(args.query)

    if args.module:
        results = [r for r in results if args.module in r.get("module", "")]

    if args.format == "text":
        if not results:
            print(f"No results for '{args.query}'")
        else:
            print(yq.to_text(results))
    else:
        if args.flat:
            print(json.dumps(results, indent=2, ensure_ascii=False))
        else:
            # Build a minimal tree
            tree: dict[str, Any] = {"query": args.query, "count": len(results), "nodes": results[:20]}
            if len(results) > 20:
                tree["truncated"] = True
                tree["total"] = len(results)
            print(json.dumps(tree, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
