import pytest

from chronos.evidence import Claim, Level, combine


def test_agreeing_sources_corroborate():
    c = combine("height", [(33.0, 1.0, "sanborn"), (33.8, 0.8, "film")])
    assert c.level is Level.CORROBORATED and 33.0 < c.value < 33.8 and c.sigma < 0.8


def test_conflict_is_reported_not_averaged():
    c = combine("height", [(40.0, 0.5, "sanborn"), (33.0, 1.0, "film")])
    assert c.level is Level.OBSERVED and c.value == 40.0 and "CONFLICT" in c.note


def test_same_source_twice_is_not_corroboration():
    assert combine("height", [(33.0, 1, "film"), (33.1, 1, "film")]).level is Level.OBSERVED
    with pytest.raises(ValueError):
        Claim("height", 33.0, Level.CORROBORATED, ["film", "film"])


def test_no_evidence_is_unknown_and_unknown_has_no_value():
    assert combine("height", []).level is Level.UNKNOWN
    with pytest.raises(ValueError):
        Claim("height", 10.0, Level.UNKNOWN)
