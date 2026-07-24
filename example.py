"""Runnable demo for the ``semver_py`` module.

Run:  python example.py
"""

from semver_py import Version, compare, satisfies


def main() -> None:
    # Parse and inspect a version.
    v = Version.parse("1.4.2-rc.1+build.7")
    print(f"parsed {v}: major={v.major} minor={v.minor} "
          f"patch={v.patch} prerelease={v.prerelease} build={v.build!r}")

    # Compare two versions (build metadata is ignored in precedence).
    print("compare('1.2.3', '1.10.0') ->", compare("1.2.3", "1.10.0"))  # -1
    print("compare('1.0.0-alpha', '1.0.0') ->", compare("1.0.0-alpha", "1.0.0"))  # -1

    # Sort a list of versions by precedence.
    versions = [Version.parse(s) for s in ("1.0.0", "1.0.0-alpha", "1.0.0-beta.2", "0.9.9")]
    print("sorted:", ", ".join(str(x) for x in sorted(versions)))

    # Check range satisfaction.
    print("2.3.1 satisfies ^2.1.0 ->", satisfies("2.3.1", "^2.1.0"))   # True
    print("3.0.0 satisfies ^2.1.0 ->", satisfies("3.0.0", "^2.1.0"))   # False
    print("1.2.9 satisfies ~1.2.3 ->", satisfies("1.2.9", "~1.2.3"))   # True
    print("1.5.0 satisfies '>=1.2.0 <2.0.0' ->",
          satisfies("1.5.0", ">=1.2.0 <2.0.0"))                        # True


if __name__ == "__main__":
    main()
