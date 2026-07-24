"""Test suite for the ``semver_py`` module (SemVer 2.0.0).

Run with:  python -m pytest -q
"""

import pytest

from semver_py import Version, compare, satisfies


# --------------------------------------------------------------------- parsing
@pytest.mark.parametrize(
    "text, parts",
    [
        ("0.0.0", (0, 0, 0)),
        ("1.2.3", (1, 2, 3)),
        ("10.20.30", (10, 20, 30)),
        ("1.0.0-alpha", (1, 0, 0)),
        ("1.0.0-alpha.1", (1, 0, 0)),
        ("1.0.0+build.5", (1, 0, 0)),
        ("1.0.0-beta+exp.sha.5114f85", (1, 0, 0)),
    ],
)
def test_parse_valid(text, parts):
    v = Version.parse(text)
    assert (v.major, v.minor, v.patch) == parts


def test_parse_extracts_prerelease_and_build():
    v = Version.parse("1.2.3-rc.1+build.99")
    assert v.prerelease == ("rc", 1)
    assert v.build == "build.99"


def test_numeric_prerelease_is_int():
    v = Version.parse("1.0.0-1.beta")
    assert v.prerelease == (1, "beta")
    assert isinstance(v.prerelease[0], int)


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "1",
        "1.2",
        "1.2.3.4",
        "v1.2.3",
        "1.2.3-",
        "01.2.3",          # leading zero in core
        "1.02.3",
        "1.2.3-01",        # leading zero in numeric prerelease
        "1.2.x",
        "1.2.3-beta_1",    # underscore not allowed
        "-1.0.0",
        "1.2.3+",
        "not a version",
    ],
)
def test_parse_invalid_raises(bad):
    with pytest.raises(ValueError):
        Version.parse(bad)


def test_parse_non_string_raises():
    with pytest.raises(ValueError):
        Version.parse(123)  # type: ignore[arg-type]


def test_roundtrip_str():
    for text in ("1.2.3", "1.0.0-alpha.1", "1.2.3-rc.1+build.5"):
        assert str(Version.parse(text)) == text


# ------------------------------------------------------------------ precedence
def test_core_numeric_precedence():
    assert compare("2.0.0", "1.9.9") == 1
    assert compare("1.2.0", "1.10.0") == -1
    assert compare("1.0.1", "1.0.0") == 1
    assert compare("1.2.3", "1.2.3") == 0


def test_prerelease_lower_than_release():
    assert compare("1.0.0-alpha", "1.0.0") == -1
    assert compare("1.0.0", "1.0.0-alpha") == 1


def test_build_metadata_ignored_in_compare():
    assert compare("1.0.0+build.1", "1.0.0+build.2") == 0
    assert compare("1.0.0", "1.0.0+anything") == 0
    assert Version.parse("1.0.0+a") == Version.parse("1.0.0+b")


def test_canonical_prerelease_ordering():
    # The exact ordering example from the SemVer 2.0.0 spec (section 11).
    order = [
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-alpha.beta",
        "1.0.0-beta",
        "1.0.0-beta.2",
        "1.0.0-beta.11",
        "1.0.0-rc.1",
        "1.0.0",
    ]
    versions = [Version.parse(s) for s in order]
    for lower, higher in zip(versions, versions[1:]):
        assert lower < higher, f"{lower} should be < {higher}"
        assert higher > lower
    # Sorting a shuffled copy must reproduce the canonical order.
    shuffled = list(reversed(versions))
    assert sorted(shuffled) == versions


def test_numeric_prerelease_field_beats_alphanumeric():
    # 1.0.0-alpha.1 (numeric field 1) < 1.0.0-alpha.beta (alphanumeric field)
    assert compare("1.0.0-alpha.1", "1.0.0-alpha.beta") == -1


def test_more_prerelease_fields_higher_when_prefix_equal():
    assert compare("1.0.0-alpha", "1.0.0-alpha.1") == -1


def test_total_ordering_operators():
    a = Version.parse("1.2.3")
    b = Version.parse("1.2.4")
    assert a < b and a <= b and b > a and b >= a and a != b
    assert a <= Version.parse("1.2.3")
    assert a >= Version.parse("1.2.3")


def test_hashable_ignores_build():
    s = {Version.parse("1.0.0+x"), Version.parse("1.0.0+y")}
    assert len(s) == 1


# ------------------------------------------------------------------- satisfies
@pytest.mark.parametrize(
    "version, spec, expected",
    [
        ("1.2.3", "1.2.3", True),
        ("1.2.3", "=1.2.3", True),
        ("1.2.4", "1.2.3", False),
        ("1.2.4", ">1.2.3", True),
        ("1.2.3", ">1.2.3", False),
        ("1.2.3", ">=1.2.3", True),
        ("1.2.2", "<1.2.3", True),
        ("1.2.3", "<1.2.3", False),
        ("1.2.3", "<=1.2.3", True),
        ("2.0.0", "<=1.2.3", False),
    ],
)
def test_satisfies_operators(version, spec, expected):
    assert satisfies(version, spec) is expected


@pytest.mark.parametrize(
    "version, spec, expected",
    [
        # ^1.2.3  -> >=1.2.3 <2.0.0
        ("1.2.3", "^1.2.3", True),
        ("1.9.9", "^1.2.3", True),
        ("1.2.2", "^1.2.3", False),
        ("2.0.0", "^1.2.3", False),
        # ^0.2.3  -> >=0.2.3 <0.3.0  (0.x: minor is the "breaking" digit)
        ("0.2.5", "^0.2.3", True),
        ("0.3.0", "^0.2.3", False),
        ("0.2.2", "^0.2.3", False),
        # ^0.0.3  -> >=0.0.3 <0.0.4
        ("0.0.3", "^0.0.3", True),
        ("0.0.4", "^0.0.3", False),
    ],
)
def test_satisfies_caret(version, spec, expected):
    assert satisfies(version, spec) is expected


@pytest.mark.parametrize(
    "version, spec, expected",
    [
        # ~1.2.3 -> >=1.2.3 <1.3.0
        ("1.2.3", "~1.2.3", True),
        ("1.2.9", "~1.2.3", True),
        ("1.3.0", "~1.2.3", False),
        ("1.2.2", "~1.2.3", False),
        # ~1.2 -> >=1.2.0 <1.3.0
        ("1.2.0", "~1.2", True),
        ("1.3.0", "~1.2", False),
        # ~1 -> >=1.0.0 <2.0.0
        ("1.5.9", "~1", True),
        ("2.0.0", "~1", False),
    ],
)
def test_satisfies_tilde(version, spec, expected):
    assert satisfies(version, spec) is expected


@pytest.mark.parametrize(
    "version, spec, expected",
    [
        ("1.5.0", ">=1.2.0 <2.0.0", True),
        ("1.2.0", ">=1.2.0 <2.0.0", True),
        ("2.0.0", ">=1.2.0 <2.0.0", False),
        ("1.1.0", ">=1.2.0 <2.0.0", False),
        # comma-joined AND range
        ("1.5.0", ">=1.2.0, <2.0.0", True),
        ("2.1.0", ">1.0.0 <=3.0.0", True),
        # operator with a space before the version
        ("1.5.0", ">= 1.2.0 < 2.0.0", True),
    ],
)
def test_satisfies_and_ranges(version, spec, expected):
    assert satisfies(version, spec) is expected


def test_satisfies_invalid_spec_raises():
    with pytest.raises(ValueError):
        satisfies("1.2.3", "not-a-range")
    with pytest.raises(ValueError):
        satisfies("1.2.3", "")


def test_satisfies_invalid_version_raises():
    with pytest.raises(ValueError):
        satisfies("nope", ">=1.0.0")


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
