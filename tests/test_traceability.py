"""CP-018 — check local traceability without executing the other test suites."""

import ast
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/tracabilite.md"
SPEC = ROOT.parent / "CortexMemory/docs/cahier-des-charges.md"
MATRIX = DOC.read_text(encoding="utf-8")
ROWS = [
    line.strip("|").split(" | ")
    for line in MATRIX.splitlines()
    if re.match(r"^\| \w+\d+ \|", line)
]
LINK = re.compile(r"\[(test_\w+)\]\(\.\./(tests/test_\w+\.py)\)")


def test_requirements_and_evidence():
    spec = SPEC.read_text(encoding="utf-8")
    ids = set(re.findall(r"^\| ((?:ID|T)\d+) \|", spec, re.MULTILINE))
    assert ids
    for prefix, count in (("A", 6), ("R", 6), ("Mém", 5), ("E", 3)):
        ids.update(f"{prefix}{i}" for i in range(1, count + 1))
    keys = []
    for row in ROWS:
        ref, requirement, level, proof, limits = (cell.strip() for cell in row)
        keys.append(ref)
        assert requirement and limits, ref
        assert level in {"Simulé", "Partiel", "Externe"}, ref
        if level == "Externe":
            assert proof == "—", ref
        else:
            assert LINK.findall(proof) and not LINK.sub("", proof).strip(), ref
    assert Counter(keys) == Counter(ids)


def test_local_pytest_references():
    # A separate collection also works for a targeted run of this file alone.
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "--color=no",
            "-o",
            "addopts=",
            "tests",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    collected = {
        line.split("[", 1)[0]
        for line in result.stdout.splitlines()
        if line.startswith("tests/") and "::" in line
    }
    collected = {
        node
        for node in collected
        if not node.startswith("tests/test_traceability.py::")
    }
    linked = {f"{path}::{name}" for name, path in LINK.findall(MATRIX)}
    assert collected == linked


def test_external_references_exist():
    for path in re.findall(r"\]\((\.\./\.\./[^)]+)\)", MATRIX):
        assert (DOC.parent / path).is_file()
    references = re.findall(r"\]\((\.\./\.\./CortexMemory/tests/\w+.py)\)(.*)", MATRIX)
    assert references
    assert set(
        re.findall(r"\bM[0-9]+\b", MATRIX.split("## Pistes externes")[0])
    ) == set(re.findall(r"\bM[0-9]+\b", MATRIX.split("## Pistes externes")[1]))
    for path, description in references:
        module = ast.parse((DOC.parent / path).read_text(encoding="utf-8"))
        names = {node.name for node in module.body if isinstance(node, ast.FunctionDef)}
        expected = set(re.findall(r"`(test_\w+)`", description))
        assert expected and expected <= names
