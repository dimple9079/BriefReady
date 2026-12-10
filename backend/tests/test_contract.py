"""Keep docs/openapi.json and docs/API_CONTRACT.md synchronized with the code."""

import json
import re
from pathlib import Path

from app.main import create_app

DOCS = Path(__file__).resolve().parents[2] / "docs"


def test_openapi_json_is_current():
    committed = json.loads((DOCS / "openapi.json").read_text(encoding="utf-8"))
    assert committed == create_app().openapi(), "docs/openapi.json is stale: run `python scripts/export_openapi.py`"


def test_every_route_is_documented_in_contract():
    contract = (DOCS / "API_CONTRACT.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"\| (GET|POST|PUT|PATCH|DELETE) \| `([^`]*)`", contract))
    paths = create_app().openapi()["paths"]
    prefixes = ("/api/v1/projects/{project_id}", "/api/v1/projects", "")
    for path, ops in paths.items():
        for method in ops:
            m = method.upper()
            candidates = {path} | {path.removeprefix(p) for p in prefixes if p and path.startswith(p)}
            normalised = {re.sub(r"\{[a-z_]+\}", "{}", c) for c in candidates}
            doc_norm = {(dm, re.sub(r"\{[a-z_]+\}", "{}", dp.split("?")[0])) for dm, dp in documented}
            assert any((m, n) in doc_norm for n in normalised), f"{m} {path} missing from API_CONTRACT.md"
