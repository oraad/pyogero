"""The release helper script used by the release workflows."""

import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "release_script", Path(__file__).resolve().parent.parent / "tools" / "release.py"
)
release = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(release)

CHANGELOG = """# Changelog

## Unreleased

- Add a thing.
- Fix another.

## 0.14.3

- Old fix.

## 0.14.2

- Older.
"""


@pytest.mark.parametrize(
    ("current", "kind", "expected"),
    [
        ("0.14.3", "patch", "0.14.4"),
        ("0.14.3", "minor", "0.15.0"),
        ("0.14.3", "major", "1.0.0"),
        ("1.2.3", "minor", "1.3.0"),
    ],
)
def test_bump_version(current, kind, expected) -> None:
    assert release.bump_version(current, kind) == expected


@pytest.mark.parametrize("bad", ["1.2", "1.2.3rc1", "v1.2.3", ""])
def test_unsupported_versions_are_rejected(bad) -> None:
    with pytest.raises(release.ReleaseError):
        release.bump_version(bad, "patch")


def test_unknown_bump_is_rejected() -> None:
    with pytest.raises(release.ReleaseError):
        release.bump_version("0.1.0", "huge")


@pytest.mark.parametrize(
    ("subjects", "current", "expected"),
    [
        (["fix: a", "chore(deps): b", "ci: c"], "0.14.3", "patch"),
        (["fix: a", "feat: b"], "0.14.3", "minor"),
        (["feat(api): b"], "1.2.3", "minor"),
        (["feat!: break"], "0.14.3", "minor"),  # 0.x stays below 1.0.0
        (["feat!: break"], "1.2.3", "major"),
        (["fix: x\n\nBREAKING CHANGE: y"], "2.0.0", "major"),
        (["Merge pull request #1 from x/y", "Add .gitattributes"], "0.14.3", "patch"),
        ([], "0.14.3", "patch"),
    ],
)
def test_detect_bump(subjects, current, expected) -> None:
    assert release.detect_bump(subjects, current) == expected


def test_update_pyproject_only_touches_the_project_version() -> None:
    text = '[project]\nname = "x"\nversion = "0.14.3"\n\n[tool.other]\nversion = "9"\n'
    updated = release.update_pyproject(text, "0.15.0")
    assert 'version = "0.15.0"' in updated
    assert '[tool.other]\nversion = "9"' in updated
    assert release.read_version(updated) == "0.15.0"


def test_read_version_requires_a_static_version() -> None:
    with pytest.raises(release.ReleaseError):
        release.read_version('[project]\ndynamic = ["version"]\n')


def test_prepare_changelog_moves_entries_and_keeps_a_new_unreleased() -> None:
    result = release.prepare_changelog(CHANGELOG, "0.15.0")
    assert result.startswith(
        "# Changelog\n\n## Unreleased\n\n## 0.15.0\n\n- Add a thing."
    )
    assert "## 0.14.3\n\n- Old fix." in result
    assert result.index("## 0.15.0") < result.index("## 0.14.3")
    assert result.count("## Unreleased") == 1


def test_prepare_changelog_refuses_an_empty_unreleased() -> None:
    empty = CHANGELOG.replace("- Add a thing.\n- Fix another.\n", "")
    with pytest.raises(release.ReleaseError, match="empty"):
        release.prepare_changelog(empty, "0.15.0")


def test_prepare_changelog_refuses_a_duplicate_version() -> None:
    with pytest.raises(release.ReleaseError, match="already"):
        release.prepare_changelog(CHANGELOG, "0.14.3")


def test_prepare_changelog_requires_the_section() -> None:
    with pytest.raises(release.ReleaseError, match="Unreleased"):
        release.prepare_changelog("# Changelog\n\n## 0.1.0\n\n- x\n", "0.2.0")


def test_release_notes_extracts_one_section() -> None:
    assert release.release_notes(CHANGELOG, "0.14.3") == "- Old fix."
    prepared = release.prepare_changelog(CHANGELOG, "0.15.0")
    assert release.release_notes(prepared, "0.15.0") == "- Add a thing.\n- Fix another."
    assert release.release_notes(CHANGELOG, "0.14.2") == "- Older."


def test_release_notes_for_an_unknown_version_point_at_the_changelog() -> None:
    assert "CHANGELOG.md" in release.release_notes(CHANGELOG, "9.9.9")


def test_prepare_end_to_end(tmp_path, monkeypatch) -> None:
    pyproject = tmp_path / "pyproject.toml"
    changelog = tmp_path / "CHANGELOG.md"
    pyproject.write_text('[project]\nversion = "0.14.3"\n', encoding="utf-8")
    changelog.write_text(CHANGELOG, encoding="utf-8")
    output = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(release, "PYPROJECT", pyproject)
    monkeypatch.setattr(release, "CHANGELOG", changelog)
    monkeypatch.setattr(release, "_last_tag", lambda: "v0.14.3")
    monkeypatch.setattr(
        release,
        "_git",
        lambda *args: "" if args[0] == "tag" else "feat: new\nfix: old",
    )

    assert release.main(["prepare"]) == 0

    assert release.read_version(pyproject.read_text(encoding="utf-8")) == "0.15.0"
    assert "## 0.15.0" in changelog.read_text(encoding="utf-8")
    assert output.read_text(encoding="utf-8").splitlines() == [
        "version=0.15.0",
        "bump=minor",
    ]


def test_prepare_refuses_when_the_tag_and_version_disagree(
    tmp_path, monkeypatch
) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nversion = "0.14.3"\n', encoding="utf-8")
    monkeypatch.setattr(release, "PYPROJECT", pyproject)
    monkeypatch.setattr(release, "CHANGELOG", tmp_path / "CHANGELOG.md")
    monkeypatch.setattr(release, "_last_tag", lambda: "v0.14.2")
    assert release.main(["prepare"]) == 1


def test_check_tag(tmp_path, monkeypatch) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nversion = "0.15.0"\n', encoding="utf-8")
    monkeypatch.setattr(release, "PYPROJECT", pyproject)
    assert release.main(["check-tag", "v0.15.0"]) == 0
    assert release.main(["check-tag", "v0.14.3"]) == 1
