"""Version bump, changelog and release-note helpers used by the release workflows.

Standard library only, so the workflows can run it before anything is installed.

    python tools/release.py prepare [--bump auto|patch|minor|major]
    python tools/release.py notes VERSION
    python tools/release.py check-tag TAG
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = ROOT / "pyproject.toml"
CHANGELOG = ROOT / "CHANGELOG.md"

VERSION_RE = re.compile(r'^version = "(?P<v>[^"]+)"$', re.MULTILINE)
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
# Conventional-commit subjects, e.g. "feat(api)!: ..." or "fix: ...".
SUBJECT_RE = re.compile(r"^(?P<type>[a-z]+)(\([^)]*\))?(?P<bang>!)?:")
UNRELEASED = "## Unreleased"


class ReleaseError(Exception):
    """Something prevents a release from being prepared."""


def read_version(pyproject: str) -> str:
    """Return the project version from ``pyproject.toml`` text."""
    match = VERSION_RE.search(pyproject)
    if match is None:
        msg = "No static `version = ...` found in pyproject.toml"
        raise ReleaseError(msg)
    return match["v"]


def parse(version: str) -> tuple[int, int, int]:
    """Parse ``X.Y.Z``; pre-release and local versions are not supported."""
    match = SEMVER_RE.match(version)
    if match is None:
        msg = f"Unsupported version {version!r}: expected X.Y.Z"
        raise ReleaseError(msg)
    major, minor, patch = (int(part) for part in match.groups())
    return major, minor, patch


def bump_version(current: str, kind: str) -> str:
    """Return ``current`` bumped by ``patch``, ``minor`` or ``major``."""
    major, minor, patch = parse(current)
    if kind == "major":
        return f"{major + 1}.0.0"
    if kind == "minor":
        return f"{major}.{minor + 1}.0"
    if kind == "patch":
        return f"{major}.{minor}.{patch + 1}"
    msg = f"Unknown bump {kind!r}"
    raise ReleaseError(msg)


def detect_bump(subjects: list[str], current: str) -> str:
    """Infer the bump from commit subjects since the last release.

    ``feat`` means minor and a ``!`` or ``BREAKING CHANGE`` means major, except
    that 0.x versions never go to 1.0.0 by themselves (breaking becomes minor).
    Everything else is a patch. Merge commits are ignored.
    """
    kind = "patch"
    breaking = False
    for subject in subjects:
        if subject.startswith("Merge "):
            continue
        match = SUBJECT_RE.match(subject)
        if match is None:
            continue
        if match["bang"] or "BREAKING CHANGE" in subject:
            breaking = True
        if match["type"] == "feat":
            kind = "minor"
    if breaking:
        return "minor" if parse(current)[0] == 0 else "major"
    return kind


def update_pyproject(text: str, version: str) -> str:
    """Return ``pyproject.toml`` text with ``version`` set."""
    read_version(text)
    return VERSION_RE.sub(f'version = "{version}"', text, count=1)


def _unreleased_span(text: str) -> tuple[int, int]:
    start = text.find(UNRELEASED)
    if start == -1:
        msg = f"CHANGELOG.md has no '{UNRELEASED}' section"
        raise ReleaseError(msg)
    body_start = start + len(UNRELEASED)
    following = re.search(r"^## ", text[body_start:], re.MULTILINE)
    end = body_start + following.start() if following else len(text)
    return body_start, end


def prepare_changelog(text: str, version: str) -> str:
    """Move the Unreleased entries under ``## version`` and leave a new Unreleased."""
    body_start, end = _unreleased_span(text)
    entries = text[body_start:end].strip()
    if not entries:
        msg = "The Unreleased section of CHANGELOG.md is empty; nothing to release"
        raise ReleaseError(msg)
    if re.search(rf"^## {re.escape(version)}\b", text, re.MULTILINE):
        msg = f"CHANGELOG.md already has a section for {version}"
        raise ReleaseError(msg)
    head = text[: text.find(UNRELEASED)]
    return f"{head}{UNRELEASED}\n\n## {version}\n\n{entries}\n\n{text[end:].lstrip()}"


def release_notes(text: str, version: str) -> str:
    """Return the changelog section for ``version`` (a short pointer if missing)."""
    match = re.search(rf"^## {re.escape(version)}\b.*$", text, re.MULTILINE)
    if match is None:
        return f"See [CHANGELOG.md](CHANGELOG.md) for the changes in {version}."
    following = re.search(r"^## ", text[match.end() :], re.MULTILINE)
    end = match.end() + following.start() if following else len(text)
    return text[match.end() : end].strip() or (
        f"See [CHANGELOG.md](CHANGELOG.md) for the changes in {version}."
    )


def _git(*args: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _last_tag() -> str | None:
    try:
        return _git("describe", "--tags", "--abbrev=0", "--match", "v*")
    except subprocess.CalledProcessError:
        return None


def _set_output(name: str, value: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{name}={value}\n")


def cmd_prepare(bump: str) -> int:
    """Bump the version and move the changelog; print and export the new version."""
    pyproject = PYPROJECT.read_text(encoding="utf-8")
    current = read_version(pyproject)
    tag = _last_tag()
    if tag is not None and tag.removeprefix("v") != current:
        msg = f"pyproject.toml is at {current} but the latest tag is {tag}"
        raise ReleaseError(msg)
    if bump == "auto":
        subjects = (
            _git("log", "--format=%s", f"{tag}..HEAD").splitlines() if tag else []
        )
        bump = detect_bump(subjects, current)
    version = bump_version(current, bump)
    if _git("tag", "--list", f"v{version}"):
        msg = f"Tag v{version} already exists"
        raise ReleaseError(msg)
    changelog = prepare_changelog(CHANGELOG.read_text(encoding="utf-8"), version)
    PYPROJECT.write_text(update_pyproject(pyproject, version), encoding="utf-8")
    CHANGELOG.write_text(changelog, encoding="utf-8")
    _set_output("version", version)
    _set_output("bump", bump)
    print(f"{current} -> {version} ({bump})")  # noqa: T201
    return 0


def cmd_notes(version: str) -> int:
    """Print the release notes for ``version``."""
    print(release_notes(CHANGELOG.read_text(encoding="utf-8"), version))  # noqa: T201
    return 0


def cmd_check_tag(tag: str) -> int:
    """Fail unless ``tag`` matches the version in ``pyproject.toml``."""
    current = read_version(PYPROJECT.read_text(encoding="utf-8"))
    if tag != f"v{current}":
        msg = f"Tag {tag} does not match pyproject.toml version {current}"
        raise ReleaseError(msg)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the command line interface."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare", help="bump version and changelog")
    prepare.add_argument(
        "--bump", choices=["auto", "patch", "minor", "major"], default="auto"
    )
    notes = sub.add_parser("notes", help="print the changelog section for a version")
    notes.add_argument("version")
    check = sub.add_parser("check-tag", help="check a tag against pyproject.toml")
    check.add_argument("tag")
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            return cmd_prepare(args.bump)
        if args.command == "notes":
            return cmd_notes(args.version)
        return cmd_check_tag(args.tag)
    except ReleaseError as err:
        print(f"error: {err}", file=sys.stderr)  # noqa: T201
        return 1


if __name__ == "__main__":
    sys.exit(main())
