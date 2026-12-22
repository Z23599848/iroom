"""Validate registry and trace links; structural validation is not acceptance."""
import ast
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r"^[A-Z]+-(?:[A-Z][0-9]+|[0-9]+)$")
STATES = {"planned", "partial", "implemented", "verified", "accepted", "deferred"}


def validate(root=ROOT):
    root = Path(root).resolve()
    def read(path):
        return json.loads((root / path).read_text(encoding="utf-8"))
    def require(condition, message):
        if not condition:
            raise ValueError(message)
    def local(path):
        p = (root / path).resolve()
        require(p.is_relative_to(root) and p.is_file(), "Missing/unsafe path: " + path)
        return p

    req = read("specifications/requirements.json")["requirements"]
    traces = read("specifications/traceability/rtm.json")["traceability"]
    by_id = {r["id"]: r for r in req}
    by_trace = {r["requirement"]: r for r in traces}
    require(len(by_id) == len(req) and len(by_trace) == len(traces), "Duplicate ID")
    require(set(by_id) == set(by_trace), "RTM coverage mismatch")
    required = ("id", "category", "description", "rationale", "priority", "phase",
                "dependencies", "acceptance", "verification", "status", "issue")
    for rid, r in by_id.items():
        require(ID.fullmatch(rid), "Bad ID: " + rid)
        require(all(k in r for k in required), "Missing fields: " + rid)
        require(all(isinstance(r[k], str) and r[k].strip() for k in
                    ("category", "description", "rationale", "acceptance", "verification")),
                "Empty text: " + rid)
        require(r["status"] in STATES and r["priority"] in {"must", "should", "could"},
                "Bad status/priority: " + rid)
        require(r["phase"] in {f"P{i}" for i in range(7)}, "Bad phase: " + rid)
        require(type(r["issue"]) is int and r["issue"] > 0, "Invalid issue: " + rid)
        require(isinstance(r["dependencies"], list), "Bad dependencies: " + rid)
        require(set(r["dependencies"]) <= set(by_id), "Unknown dependency: " + rid)
        t = by_trace[rid]
        require(t["issue"] == r["issue"], "Issue mismatch: " + rid)
        local(t["design"])
        for path in t["implementation"]:
            local(path)
        for reference in t["tests"]:
            path, symbol = reference.split("::", 1)
            cls, method = symbol.split(".", 1)
            tree = ast.parse(local(path).read_text(encoding="utf-8"))
            require(any(isinstance(n, ast.ClassDef) and n.name == cls and
                        any(isinstance(m, ast.FunctionDef) and m.name == method for m in n.body)
                        for n in tree.body), "Missing test: " + reference)
        for path in t["evidence"]:
            ev = json.loads(local(path).read_text(encoding="utf-8"))
            require(rid in ev["requirements"], "Evidence mismatch: " + rid)
            require(re.fullmatch(r"[0-9a-f]{40}", ev["commit"]), "Bad evidence commit")
            require(ev["verdict"] in {"pass", "fail", "blocked"}, "Bad verdict")
        if r["status"] in {"verified", "accepted"}:
            require(t["implementation"] and t["tests"] and t["evidence"] and
                    t["verification_state"] == "verified", "Missing verification: " + rid)
            require(any(read(p)["verdict"] == "pass" for p in t["evidence"]),
                    "Missing passing evidence: " + rid)
        if r["status"] == "accepted":
            require(t["review"] == "independent-accepted", "Missing independent review: " + rid)
    active, done = set(), set()
    def visit(rid):
        require(rid not in active, "Dependency cycle: " + rid)
        if rid in done:
            return
        active.add(rid)
        for dep in by_id[rid]["dependencies"]:
            visit(dep)
        active.remove(rid)
        done.add(rid)
    for rid in by_id:
        visit(rid)
    risks = read("docs/planning/risks.json")["risks"]
    require(len({r["id"] for r in risks}) == len(risks), "Duplicate risk ID")
    for risk in risks:
        require(set(risk["requirements"]) <= set(by_id), "Unknown risk requirement")
    return len(req), len(risks)


if __name__ == "__main__":
    count, risks = validate()
    print(f"Validated {count} requirement/RTM pairs and {risks} risk references.")
