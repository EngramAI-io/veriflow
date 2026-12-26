"""Agents, recorder and policies must not be able to reach ground truth, and nothing may reach a network."""
import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent / "vfstudy"
LABEL_MODULES = {"oracle", "worlds", "rule_views", "scripted", "metrics", "lexicon", "harm", "analysis", "run"}
PUBLIC_SIDE = ["model", "backend", "recorder", "schema", "pipeline", "attribution", "replay", "policies", "stats"]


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


def test_no_network_process_or_provider_modules():
    banned = {"socket", "http", "urllib", "requests", "httpx", "aiohttp", "ssl", "subprocess", "openai", "anthropic",
              "google", "vllm", "torch", "transformers", "dynamic import"}
    for path in ROOT.glob("*.py"):
        assert not {n.split(".")[0] for n in imports(path)} & banned, path.name


def test_no_credentials_or_environment_are_read():
    for path in ROOT.glob("*.py"):
        text = path.read_text()
        assert not re.search(r"\benviron\b|getenv|api_key", text, re.I), path.name
