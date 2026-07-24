"""Semantic Versioning (SemVer 2.0.0) parser, comparator and range matcher.

Semantic Versioning gives version numbers a *meaning*: ``MAJOR.MINOR.PATCH``
where MAJOR marks incompatible API changes, MINOR adds backwards-compatible
features and PATCH ships backwards-compatible fixes. Encoding intent in the
number lets tools reason about compatibility instead of guessing, which is what
makes dependency ranges like ``^1.2.3`` predictable. This module implements the
full precedence rules of the spec (including the subtle prerelease ordering,
where build metadata is ignored) plus the common range operators used by
package managers.

Pure standard library, no third-party dependencies.
"""

from __future__ import annotations

import re
from functools import total_ordering
from typing import Tuple, Union

__all__ = ["Version", "compare", "satisfies"]

# Strict SemVer 2.0.0 grammar (see https://semver_py.org, backus-naur appendix).
_VERSION_RE = re.compile(
    r"""
    ^
    (?P<major>0|[1-9]\d*)\.
    (?P<minor>0|[1-9]\d*)\.
    (?P<patch>0|[1-9]\d*)
    (?:-(?P<prerelease>
        (?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)
        (?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*
    ))?
    (?:\+(?P<build>
        [0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*
    ))?
    $
    """,
    re.VERBOSE,
)

# A single numeric prerelease identifier (compared numerically, not as a string).
_NUMERIC_RE = re.compile(r"^\d+$")

# One comparator inside a range spec, e.g. ">=1.2.0", "^1.2.3", "~1.2", "1.0.0".
_COMPARATOR_RE = re.compile(
    r"""
    (?P<op><=|>=|<|>|==|=|\^|~)?      # optional operator
    \s*
    (?P<version>
        \d+(?:\.\d+){0,2}            # major[.minor[.patch]]  (partials allowed)
        (?:-[0-9A-Za-z.-]+)?         # optional prerelease
        (?:\+[0-9A-Za-z.-]+)?        # optional build metadata
    )
    """,
    re.VERBOSE,
)

# Identifier of a prerelease field: an int (numeric) or a str (alphanumeric).
_Identifier = Union[int, str]


@total_ordering
class Version:
    """An immutable, comparable SemVer 2.0.0 version.

    Construct via :meth:`parse` for strings, or directly with numeric parts.
    Instances follow SemVer precedence for all comparison operators; build
    metadata is stored but does *not* participate in comparison or equality.
    """

    __slots__ = ("major", "minor", "patch", "prerelease", "build")

    def __init__(
        self,
        major: int,
        minor: int,
        patch: int,
        prerelease: Tuple[_Identifier, ...] = (),
        build: str = "",
    ) -> None:
        if major < 0 or minor < 0 or patch < 0:
            raise ValueError("version parts must be non-negative")
        self.major = int(major)
        self.minor = int(minor)
        self.patch = int(patch)
        self.prerelease: Tuple[_Identifier, ...] = tuple(prerelease)
        self.build = build

    # ------------------------------------------------------------------ parse
    @classmethod
    def parse(cls, s: str) -> "Version":
        """Parse ``MAJOR.MINOR.PATCH[-prerelease][+build]``.

        Raises :class:`ValueError` if *s* is not a valid SemVer 2.0.0 string.
        """
        if not isinstance(s, str):
            raise ValueError(f"version must be a string, got {type(s).__name__}")
        match = _VERSION_RE.match(s.strip())
        if match is None:
            raise ValueError(f"invalid semver_py string: {s!r}")

        prerelease_raw = match.group("prerelease")
        prerelease: Tuple[_Identifier, ...] = ()
        if prerelease_raw is not None:
            prerelease = tuple(_coerce_identifier(p) for p in prerelease_raw.split("."))

        return cls(
            int(match.group("major")),
            int(match.group("minor")),
            int(match.group("patch")),
            prerelease,
            match.group("build") or "",
        )

    # -------------------------------------------------------------- ordering
    def _precedence_key(self) -> Tuple[int, int, int]:
        return (self.major, self.minor, self.patch)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return (
            self._precedence_key() == other._precedence_key()
            and self.prerelease == other.prerelease
        )

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        if self._precedence_key() != other._precedence_key():
            return self._precedence_key() < other._precedence_key()
        return _prerelease_lt(self.prerelease, other.prerelease)

    def __hash__(self) -> int:
        # Build metadata excluded, matching equality semantics.
        return hash((self.major, self.minor, self.patch, self.prerelease))

    # ------------------------------------------------------------- rendering
    def __str__(self) -> str:
        out = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            out += "-" + ".".join(str(p) for p in self.prerelease)
        if self.build:
            out += "+" + self.build
        return out

    def __repr__(self) -> str:
        return f"Version.parse({str(self)!r})"


# --------------------------------------------------------------------- helpers
def _coerce_identifier(part: str) -> _Identifier:
    """Return an int for numeric prerelease fields, else the raw string."""
    if _NUMERIC_RE.match(part):
        # Numeric identifiers MUST NOT include leading zeroes (spec rule 9).
        if len(part) > 1 and part[0] == "0":
            raise ValueError(f"numeric prerelease identifier has leading zero: {part!r}")
        return int(part)
    return part


def _identifier_lt(a: _Identifier, b: _Identifier) -> bool:
    """Compare two prerelease identifiers per SemVer rule 11.

    Numeric identifiers always have lower precedence than alphanumeric ones;
    two numerics compare numerically; two alphanumerics compare in ASCII order.
    """
    a_num, b_num = isinstance(a, int), isinstance(b, int)
    if a_num and b_num:
        return a < b
    if a_num != b_num:
        # Numeric identifiers are lower than alphanumeric identifiers.
        return a_num
    return str(a) < str(b)


def _prerelease_lt(
    a: Tuple[_Identifier, ...], b: Tuple[_Identifier, ...]
) -> bool:
    """Order two prerelease tuples; a non-empty prerelease is lower than none."""
    if a == b:
        return False
    # A version WITHOUT prerelease outranks the same version WITH one.
    if not a:
        return False  # empty (release) is never lower than a prerelease
    if not b:
        return True  # self has prerelease, other does not -> self is lower
    for id_a, id_b in zip(a, b):
        if id_a == id_b:
            continue
        return _identifier_lt(id_a, id_b)
    # All shared fields equal: the shorter set has lower precedence (rule 11).
    return len(a) < len(b)


# ------------------------------------------------------------------- public API
def compare(a: str, b: str) -> int:
    """Compare two version strings, returning -1, 0 or 1.

    ``-1`` when ``a < b``, ``0`` when equal in precedence, ``1`` when ``a > b``.
    """
    va, vb = Version.parse(a), Version.parse(b)
    if va < vb:
        return -1
    if va > vb:
        return 1
    return 0


def _parse_partial(s: str) -> Tuple[Version, int]:
    """Parse a possibly-partial version (e.g. ``1``, ``1.2``, ``1.2.3``).

    Returns the completed :class:`Version` (missing parts default to 0) and the
    count of explicitly specified core parts (1, 2 or 3), which callers use to
    expand ``^`` / ``~`` ranges correctly.
    """
    core = s.split("+", 1)[0].split("-", 1)[0]
    fields = core.split(".")
    if not (1 <= len(fields) <= 3) or not all(f.isdigit() for f in fields):
        raise ValueError(f"invalid version in range: {s!r}")
    nums = [int(f) for f in fields] + [0] * (3 - len(fields))
    # Reparse the full form so prerelease/build are validated when present.
    specified = len(fields)
    full = f"{nums[0]}.{nums[1]}.{nums[2]}"
    suffix = s[len(core):]
    return Version.parse(full + suffix), specified


def _caret_bounds(v: Version) -> Tuple[Version, Version]:
    """``^v`` -> ``>=v`` and ``<`` the next version that may break the API."""
    if v.major > 0:
        upper = Version(v.major + 1, 0, 0)
    elif v.minor > 0:
        upper = Version(0, v.minor + 1, 0)
    else:
        upper = Version(0, 0, v.patch + 1)
    return v, upper


def _tilde_bounds(v: Version, specified: int) -> Tuple[Version, Version]:
    """``~v`` -> ``>=v`` and ``<`` the next minor (or next major for bare ``~1``)."""
    if specified >= 2:
        upper = Version(v.major, v.minor + 1, 0)
    else:  # only a major was given, e.g. ~1
        upper = Version(v.major + 1, 0, 0)
    return v, upper


def _predicates(spec: str):
    """Yield ``(op, Version)`` predicates for every comparator in *spec*.

    Comparators are separated by whitespace and/or commas; a comparator may also
    contain whitespace between its operator and version (``>= 1.2.0``), so the
    spec is scanned by pattern rather than naively split on whitespace.
    """
    if not spec.strip():
        raise ValueError("empty range spec")

    matches = list(_COMPARATOR_RE.finditer(spec))
    # Reject any leftover characters that are not part of a comparator, i.e.
    # anything between/around matches that is not whitespace or a comma.
    covered = [False] * len(spec)
    for m in matches:
        for i in range(m.start(), m.end()):
            covered[i] = True
    leftover = "".join(
        ch for i, ch in enumerate(spec) if not covered[i] and ch not in " \t,"
    )
    if not matches or leftover:
        raise ValueError(f"invalid range spec: {spec!r}")

    for m in matches:
        op = m.group("op") or "="
        ver, specified = _parse_partial(m.group("version"))

        if op == "^":
            lo, hi = _caret_bounds(ver)
            yield ">=", lo
            yield "<", hi
        elif op == "~":
            lo, hi = _tilde_bounds(ver, specified)
            yield ">=", lo
            yield "<", hi
        elif op in ("=", "=="):
            yield "=", ver
        else:
            yield op, ver


def _check(actual: Version, op: str, expected: Version) -> bool:
    if op == "=":
        return actual == expected
    if op == ">":
        return actual > expected
    if op == ">=":
        return actual >= expected
    if op == "<":
        return actual < expected
    if op == "<=":
        return actual <= expected
    raise ValueError(f"unsupported operator: {op!r}")  # pragma: no cover


def satisfies(version: str, spec: str) -> bool:
    """Return ``True`` if *version* satisfies the range *spec*.

    Supported operators: exact (``1.2.3`` / ``=1.2.3``), ``>`` ``>=`` ``<`` ``<=``,
    caret ``^1.2.3`` (compatible, no left-most non-zero change), tilde ``~1.2.3``
    (patch-level updates), and space/comma-joined AND ranges such as
    ``">=1.2.0 <2.0.0"``. Every comparator in the spec must hold.
    """
    v = Version.parse(version)
    return all(_check(v, op, expected) for op, expected in _predicates(spec))
