from __future__ import annotations

import ast
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def _expr_to_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _expr_to_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    if isinstance(node, ast.Subscript):
        base = _expr_to_name(node.value)
        slice_txt = _expr_to_name(node.slice)
        return f"{base}[{slice_txt}]"
    return ast.unparse(node) if hasattr(ast, "unparse") else node.__class__.__name__


@dataclass
class DOMNode:
    name: str
    node_type: str  # 'directory', 'file', 'class', 'function', 'async_function', 'error'
    children: list[DOMNode] = field(default_factory=list)
    bases: list[str] = field(default_factory=list)
    capabilities: set[str] = field(default_factory=set)

    def to_dict(self) -> dict[str, Any]:
        res: dict[str, Any] = {
            "name": self.name,
            "type": self.node_type,
            "children": [c.to_dict() for c in self.children],
        }
        if self.bases:
            res["bases"] = self.bases
        if self.capabilities:
            res["capabilities"] = sorted(self.capabilities)
        return res


def _detect_capabilities(bases: list[str], methods: list[DOMNode]) -> set[str]:
    caps: set[str] = set()
    joined = " ".join(bases).lower()
    method_names = {m.name.lower() for m in methods}

    if "pyboy" in joined or "gamewrapper" in joined:
        caps.add("pyboy-plugin")
    if any(k in joined for k in ("btle", "ble", "bleak", "gatt")):
        caps.add("btle-transport")
    if any(k in joined for k in ("controller", "gamepad", "joyshock", "input")):
        caps.add("gamecontroller-base")
    if any(m.node_type == "async_function" for m in methods) or "notify" in method_names:
        caps.add("async-io")
    return caps


def parse_python_file(file_path: Path) -> DOMNode:
    """Parst PyBoy-, BTLE- und GameController-Plugins in einen Capability-DOM."""
    file_node = DOMNode(file_path.name, "file")
    try:
        source_code = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source_code)

        for body_node in tree.body:
            if isinstance(body_node, ast.ClassDef):
                bases = [_expr_to_name(base) for base in body_node.bases]
                methods: list[DOMNode] = []

                for sub in body_node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        func_type = "async_function" if isinstance(sub, ast.AsyncFunctionDef) else "function"
                        methods.append(DOMNode(sub.name, func_type))

                caps = _detect_capabilities(bases, methods)
                file_node.capabilities.update(caps)
                file_node.children.append(
                    DOMNode(body_node.name, "class", children=methods, bases=bases, capabilities=caps)
                )

            elif isinstance(body_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_type = "async_function" if isinstance(body_node, ast.AsyncFunctionDef) else "function"
                file_node.children.append(DOMNode(body_node.name, func_type))

    except Exception as exc:
        file_node.children.append(DOMNode(f"error: {exc}", "error"))

    return file_node


def repo_to_dom(root_path: Path, *, ignore_dirs: set[str] | None = None) -> DOMNode:
    ignored = ignore_dirs or {"__pycache__", ".git", ".venv", "venv", "node_modules"}
    root_node = DOMNode(root_path.name, "directory")
    try:
        entries = sorted(root_path.iterdir(), key=lambda p: p.name.lower())
    except OSError as exc:
        root_node.children.append(DOMNode(f"error: {exc}", "error"))
        return root_node

    for path in entries:
        if path.name.startswith(".") or path.name in ignored:
            continue
        if path.is_symlink():
            continue
        if path.is_dir():
            child_dom = repo_to_dom(path, ignore_dirs=ignored)
            root_node.capabilities.update(child_dom.capabilities)
            root_node.children.append(child_dom)
        elif path.suffix == ".py":
            file_dom = parse_python_file(path)
            root_node.capabilities.update(file_dom.capabilities)
            root_node.children.append(file_dom)

    return root_node
