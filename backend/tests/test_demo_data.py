"""The demo data is what its description says, and does not give the answers away."""

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "data" / "scripts"))

from generate_synthetic import generate  # noqa: E402

CATALOG, ROWS, LOOKUP, TRUTH = generate()


def test_sizes():
    assert (len(CATALOG), len(ROWS), len(LOOKUP), len(TRUTH)) == (130, 1000, 175, 1000)
    assert set(Counter(r["institution_key"] for r in ROWS).values()) == {200}
    assert sum(t["ocr_dirty"] for t in TRUTH) == 50
    assert sum(t["origin"] == "no_equivalent" for t in TRUTH) == 120


def test_same_seed_same_data():
    assert generate() == (CATALOG, ROWS, LOOKUP, TRUTH)
    assert generate(seed=1) != (CATALOG, ROWS, LOOKUP, TRUTH)


def test_every_row_has_an_answer():
    assert [r["row_id"] for r in ROWS] == [t["row_id"] for t in TRUTH]
    assert len({t["row_id"] for t in TRUTH}) == 1000
    codes = {c["course_code"] for c in CATALOG}
    for truth in TRUTH:
        is_match = truth["expected_decision"] == "direct_equivalent"
        assert (truth["expected_receiving_code"] in codes) == is_match


def test_rows_do_not_contain_the_answer():
    assert not {k for r in ROWS for k in r} & {k for t in TRUTH for k in t} - {"row_id"}
    assert {flag for r in ROWS for flag in r["anomaly_flags"]} == {"low_ocr_confidence"}


def test_lookup_table_agrees_with_the_answers_and_leaves_work_to_do():
    lookup = {(e["institution_key"], e["sending_code"]): e["receiving_code"] for e in LOOKUP}
    found = 0
    for row, truth in zip(ROWS, TRUTH, strict=True):
        target = lookup.get((row["institution_key"], row["course_code"]))
        if target and not truth["ocr_dirty"]:
            found += 1
            assert target == truth["expected_receiving_code"]
    assert 150 < found < 300
