import pytest

from apexsim.research.evidence import check_seal, compare_numeric, seal


def test_roundoff_tolerance_preserves_exact_decisions_counts_sources_and_seals():
    expected = {"mae": 0.5, "passed": False, "count": 3, "source_sha256": "fixed"}
    replay = {**expected, "mae": 0.5 + 1e-14}
    compare_numeric(replay, expected, atol=1e-12, rtol=1e-12)
    for change in ({"mae": 0.50001}, {"passed": True}, {"count": 4}, {"source_sha256": "changed"}):
        with pytest.raises(ValueError):
            compare_numeric({**expected, **change}, expected, atol=1e-12, rtol=1e-12)
    sealed = seal(expected)
    sealed["mae"] += 1e-14
    with pytest.raises(ValueError, match="seal"):
        check_seal(sealed)
