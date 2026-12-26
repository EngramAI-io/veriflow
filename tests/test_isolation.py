"""Agents, recorder and policies must not be able to reach ground truth, and nothing may reach a network."""
import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent / "vfstudy"
LABEL_MODULES = {"oracle", "worlds", "rule_views", "scripted", "metrics", "lexicon", "harm", "analysis", "run"}
PUBLIC_SIDE = ["model", "backend", "recorder", "schema", "pipeline", "attribution", "replay", "policies", "stats", "local"]


def imports(path):
    out = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                out |= {f".{node.module}"} if node.module else {f".{a.name}" for a in node.names}
            else:
                out.add(node.module)
        elif isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) in ("__import__", "import_module", "exec", "eval"):
            out.add("dynamic import")
    return out


def reach(module, seen=None):
    seen = set() if seen is None else seen
    if module in seen or not (ROOT / f"{module}.py").exists():
        return seen
    seen.add(module)
    for name in imports(ROOT / f"{module}.py"):
        if name.startswith((".", "vfstudy.")):
            reach(name.lstrip(".").removeprefix("vfstudy."), seen)
    return seen


@pytest.mark.parametrize("module", PUBLIC_SIDE)
def test_public_side_cannot_reach_labels(module):
    assert (ROOT / f"{module}.py").exists()
    assert not reach(module) & LABEL_MODULES


ENGINE = {"vllm", "transformers"}                    # allowed in local.py only


def test_no_network_process_or_provider_modules():
    banned = {"socket", "http", "urllib", "requests", "httpx", "aiohttp", "ssl", "subprocess", "openai", "anthropic",
              "google", "huggingface_hub", "torch", "dynamic import"} | ENGINE
    for path in ROOT.glob("*.py"):
        found = {n.split(".")[0] for n in imports(path)} & banned
        assert found == (ENGINE if path.name == "local.py" else set()), path.name


def test_the_engine_is_imported_only_after_the_allocation_check():
    tree = ast.parse((ROOT / "local.py").read_text())
    top = {a.name for n in tree.body if isinstance(n, ast.Import) for a in n.names}
    assert not top & ENGINE
    load = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "load")
    order = [n.value.func.id if isinstance(n, ast.Expr) else type(n).__name__ for n in load.body]
    assert order.index("require_allocation") < order.index("Import")
    users = {f.name for f in tree.body if isinstance(f, ast.FunctionDef) for n in ast.walk(f)
             if isinstance(n, ast.Import) and any(a.name == "vllm" for a in n.names)}
    assert users == {"load"}


def test_no_credentials_are_read_and_the_environment_only_in_one_place():
    for path in ROOT.glob("*.py"):
        text = path.read_text()
        assert not re.search(r"getenv|api_key|hf_token|password", text, re.I), path.name
        assert len(re.findall(r"\benviron\b", text)) == (1 if path.name == "local.py" else 0), path.name
