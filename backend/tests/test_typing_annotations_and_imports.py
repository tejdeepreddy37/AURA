"""
Regression test ensuring all backend/app function annotations resolve cleanly
under eager annotation evaluation (Python 3.12 compatibility).
"""
import ast
import os
from typing import get_type_hints

from app.api.v1.auth import get_clear_reset_cookie_header
from app.api.v1.governance import _sanitize_details_json


def test_auth_and_governance_annotations_resolve_eagerly():
    hints_auth = get_type_hints(get_clear_reset_cookie_header)
    assert "is_production" in hints_auth

    hints_gov = get_type_hints(_sanitize_details_json)
    assert "val" in hints_gov
    assert "return" in hints_gov


def test_no_missing_typing_imports_in_backend_app():
    typing_names = {
        "Optional", "List", "Dict", "Any", "Tuple",
        "Set", "Union", "Callable", "Sequence", "Mapping",
    }
    backend_app_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "app")
    )
    missing = []
    for root, _, files in os.walk(backend_app_dir):
        for fn in sorted(files):
            if not fn.endswith(".py"):
                continue
            path = os.path.join(root, fn)
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=path)
            imported = set()
            has_future = False
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    if node.module == "__future__" and any(a.name == "annotations" for a in node.names):
                        has_future = True
                    if node.module == "typing":
                        for a in node.names:
                            imported.add(a.asname or a.name)
            if has_future:
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    ann_nodes = [a.annotation for a in node.args.args + node.args.kwonlyargs if a.annotation]
                    if node.returns:
                        ann_nodes.append(node.returns)
                    for ann in ann_nodes:
                        for sub in ast.walk(ann):
                            if isinstance(sub, ast.Name) and sub.id in typing_names and sub.id not in imported:
                                missing.append((path, node.lineno, node.name, sub.id))
    assert missing == [], f"Missing typing imports found: {missing}"
