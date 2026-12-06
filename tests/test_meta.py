"""The invariant table and the tests must not drift apart."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_every_documented_invariant_has_a_test():
    ids = set(re.findall(r"^\| (I\d) \|", (ROOT / "docs" / "INVARIANTS.md").read_text(encoding="utf-8"), re.M))
    assert len(ids) >= 7
    src = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py") if p.name != "test_meta.py")
    for i in ids: assert re.search(rf"def test_{i}_", src), f"no test for {i}"

def test_every_test_named_for_an_invariant_is_documented():
    ids = set(re.findall(r"^\| (I\d) \|", (ROOT / "docs" / "INVARIANTS.md").read_text(encoding="utf-8"), re.M))
    src = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py") if p.name != "test_meta.py")
    assert set(re.findall(r"def test_(I\d)_", src)) <= ids
