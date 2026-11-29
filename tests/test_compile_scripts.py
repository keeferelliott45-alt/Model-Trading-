"""Compile-only check for paper/, scripts/ and research/ (these run code on import, so they are never imported)."""
import py_compile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PY_FILES = sorted(
    p for folder in ("paper", "scripts", "research") for p in (REPO / folder).rglob("*.py")
)


def test_found_python_files():
    assert PY_FILES, "expected .py files under paper/, scripts/, research/"


@pytest.mark.parametrize("path", PY_FILES, ids=lambda p: str(p.relative_to(REPO)))
def test_py_compiles(path, tmp_path):
    py_compile.compile(str(path), cfile=str(tmp_path / "out.pyc"), doraise=True)
