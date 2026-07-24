# semver-py

A small, dependency-free **Semantic Versioning (SemVer 2.0.0)** parser,
comparator and range matcher for Python.

## What & why

[Semantic Versioning](https://semver_py-py.org) gives a version number a precise
meaning: `MAJOR.MINOR.PATCH`, where **MAJOR** signals incompatible API changes,
**MINOR** adds backwards-compatible features, and **PATCH** ships
backwards-compatible fixes. Because intent is encoded in the number, tools can
reason about compatibility instead of guessing — which is exactly what makes
ranges like `^1.2.3` predictable.

This library implements the *full* precedence rules of the spec, including the
subtle parts people usually get wrong:

- a version **with** a prerelease (`1.0.0-alpha`) is **lower** than the same
  version without one (`1.0.0`);
- prerelease identifiers compare field-by-field, where numeric identifiers are
  compared numerically and rank **below** alphanumeric ones;
- **build metadata** (`+build.5`) is ignored when determining precedence.

Pure standard library — no third-party dependencies.

## Usage

```python
from semver_py-py import Version, compare, satisfies

# Parse
v = Version.parse("1.4.2-rc.1+build.7")
print(v.major, v.minor, v.patch)   # 1 4 2
print(v.prerelease)                # ('rc', 1)

# Compare (returns -1 / 0 / 1)
compare("1.2.3", "1.10.0")         # -1  (10 > 2 numerically)
compare("1.0.0-alpha", "1.0.0")    # -1  (prerelease < release)
compare("1.0.0+a", "1.0.0+b")      #  0  (build metadata ignored)

# Rich comparison operators work too
Version.parse("1.0.0-alpha") < Version.parse("1.0.0-beta")   # True
sorted([Version.parse(s) for s in ("1.1.0", "1.0.0", "1.0.0-rc.1")])

# Range matching
satisfies("2.3.1", "^2.1.0")        # True  (compatible)
satisfies("3.0.0", "^2.1.0")        # False (major bumped)
satisfies("1.2.9", "~1.2.3")        # True  (patch-level)
satisfies("1.5.0", ">=1.2.0 <2.0.0")  # True  (AND range)
```

## API

| Symbol | Description |
| --- | --- |
| `Version.parse(s)` | Parse `MAJOR.MINOR.PATCH[-prerelease][+build]`; raises `ValueError` on invalid input. |
| `Version(major, minor, patch, prerelease=(), build="")` | Construct directly from parts. |
| `Version.major` / `.minor` / `.patch` | Core version integers. |
| `Version.prerelease` | Tuple of identifiers (`int` for numeric, `str` for alphanumeric). |
| `Version.build` | Build metadata string (ignored in comparison). |
| `Version.__eq__`, `__lt__`, `__le__`, `__gt__`, `__ge__` | Full precedence comparison (via `functools.total_ordering`). |
| `compare(a, b)` | Compare two version strings; returns `-1`, `0` or `1`. |
| `satisfies(version, spec)` | `True` if `version` satisfies the range `spec`. |

### Supported range operators

| Operator | Example | Meaning |
| --- | --- | --- |
| exact | `1.2.3` or `=1.2.3` | equal precedence |
| `>` | `>1.2.3` | greater than |
| `>=` | `>=1.2.3` | greater than or equal |
| `<` | `<2.0.0` | less than |
| `<=` | `<=1.2.3` | less than or equal |
| caret `^` | `^1.2.3` | compatible: `>=1.2.3 <2.0.0` (no left-most non-zero change; `^0.2.3` → `>=0.2.3 <0.3.0`, `^0.0.3` → `>=0.0.3 <0.0.4`) |
| tilde `~` | `~1.2.3` | patch-level: `>=1.2.3 <1.3.0` |
| AND range | `>=1.2.0 <2.0.0` | space- or comma-joined; every comparator must hold |

## Tests

```
python -m pytest -q
```

## License

[MIT](LICENSE)
