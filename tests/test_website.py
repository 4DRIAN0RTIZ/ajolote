"""The website: freezing docs, its links and resources, and the outputs it shows."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ajolote.cli import main

ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website"
LATEST = WEBSITE / "content" / "latest"
EXAMPLE_CONFIG = ROOT / "config.example.toml"


def nav() -> dict:
    return json.loads((LATEST / "nav.json").read_text(encoding="utf-8"))


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A throwaway copy of the freeze script and the files it touches."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / "scripts" / "freeze-docs.sh", tmp_path / "scripts")
    shutil.copytree(LATEST, tmp_path / "website" / "content" / "latest")
    # A registry with no releases, whatever the real one holds by now.
    (tmp_path / "website" / "data").mkdir()
    tip = {"id": "latest", "channel": "latest", "status": "current"}
    (tmp_path / "website/data/versions.json").write_text(json.dumps({"versions": [tip]}))
    return tmp_path


def freeze(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(repo / "scripts" / "freeze-docs.sh"), *args],
        capture_output=True,
        text=True,
    )


def versions(repo: Path) -> list[dict]:
    return json.loads((repo / "website/data/versions.json").read_text())["versions"]


def tree(path: Path) -> dict[str, bytes]:
    return {str(p.relative_to(path)): p.read_bytes() for p in path.rglob("*") if p.is_file()}


def test_freeze_snapshots_latest_and_registers_the_release(repo: Path) -> None:
    result = freeze(repo, "v0.1.0")
    assert result.returncode == 0, result.stderr
    content = repo / "website" / "content"
    assert tree(content / "v0.1.0") == tree(content / "latest")
    latest, release = versions(repo)
    assert latest["id"] == "latest"
    assert release["id"] == "v0.1.0"
    assert release["contentDir"] == "content/v0.1.0"
    assert release["status"] == "current"


def test_a_newer_freeze_demotes_the_previous_release(repo: Path) -> None:
    freeze(repo, "v0.1.0")
    assert freeze(repo, "v0.2.0").returncode == 0
    assert [(v["id"], v["status"]) for v in versions(repo)] == [
        ("latest", "current"),
        ("v0.2.0", "current"),
        ("v0.1.0", "supported"),
    ]


@pytest.mark.parametrize("args", [(), ("0.1.0",), ("v1/../x",)])
def test_freeze_rejects_a_bad_tag_without_changing_anything(repo: Path, args) -> None:
    before = tree(repo)
    assert freeze(repo, *args).returncode == 2
    assert tree(repo) == before


def test_freeze_never_overwrites_a_release(repo: Path) -> None:
    freeze(repo, "v0.1.0")
    before = tree(repo)
    assert freeze(repo, "v0.1.0").returncode == 1
    assert tree(repo) == before


def test_every_page_in_the_navigation_exists() -> None:
    listed = [page for section in nav()["sections"] for page in section["pages"]]
    assert sorted(listed) == sorted(nav()["pages"])
    for meta in nav()["pages"].values():
        assert (LATEST / meta["file"]).is_file(), meta["file"]
    assert sorted(p.name for p in LATEST.rglob("*.md")) == sorted(
        Path(meta["file"]).name for meta in nav()["pages"].values()
    )


def test_every_command_has_its_page() -> None:
    commands = {"calc", "add", "month", "paid", "cancel", "status", "filed", "export"}
    assert commands <= set(nav()["pages"])


def test_links_between_pages_resolve() -> None:
    for page in LATEST.rglob("*.md"):
        for target in re.findall(r"\]\(([^)\s#]+\.md)(?:#[^)]*)?\)", page.read_text()):
            assert (page.parent / target).is_file(), f"{page.name}: {target}"


def test_no_resource_is_loaded_from_another_host() -> None:
    html = (WEBSITE / "index.html").read_text()
    for tag in re.findall(r"<(?:script|link|img)\b[^>]*>", html):
        assert not re.search(r'(?:src|href)="(?:https?:)?//', tag), tag
    css = (WEBSITE / "assets/css/site.css").read_text()
    assert not re.search(r"url\(\s*['\"]?(?:https?:)?//|@import", css)


def test_release_workflow_freezes_and_commits_the_docs() -> None:
    workflow = (ROOT / ".github/workflows/publish-release.yml").read_text()
    assert './scripts/freeze-docs.sh "$VERSION"' in workflow
    assert 'website/content/"$VERSION" website/data/versions.json' in workflow


def test_website_deploys_only_by_hand() -> None:
    workflow = (ROOT / ".github/workflows/deploy-website.yml").read_text()
    triggers = workflow.split("\non:\n")[1].split("\npermissions:")[0]
    assert re.findall(r"^  (\w+):", triggers, re.MULTILINE) == ["workflow_dispatch"]


def shown_outputs() -> list:
    """Every `calc` and `month` transcript on the landing page and in the docs."""
    found = []
    html = (WEBSITE / "index.html").read_text()
    for block in re.findall(r"<pre\b[^>]*><code>(.*?)</code></pre>", html, re.DOTALL):
        found.append(("index.html", re.sub(r"<[^>]+>", "", block)))
    for page in sorted(LATEST.rglob("*.md")):
        for block in re.findall(r"^```console\n(.*?)^```$", page.read_text(), re.M | re.S):
            found.append((page.name, block))
    cases = []
    for name, block in found:
        first, _, expected = block.partition("\n")
        if re.match(r"\$ ajolote (calc|month)\b", first):
            cases.append(pytest.param(first[len("$ ajolote ") :], expected, id=f"{name}: {first}"))
    return cases


@pytest.mark.parametrize("command,expected", shown_outputs())
def test_shown_outputs_are_what_the_tool_prints(
    command, expected, tmp_path, monkeypatch, capsys
) -> None:
    monkeypatch.setenv("AJOLOTE_CONFIG", str(EXAMPLE_CONFIG))
    monkeypatch.setenv("AJOLOTE_DATA_DIR", str(tmp_path))
    if command.startswith("month"):
        assert main(["add", *map(str, sorted((ROOT / "examples").glob("*.xml")))]) == 0
        capsys.readouterr()
    assert main(command.split()) == 0
    assert capsys.readouterr().out.rstrip() == expected.rstrip()


def test_freeze_refuses_a_tag_older_than_the_current_release(repo: Path) -> None:
    assert freeze(repo, "v0.2.0").returncode == 0
    before = tree(repo / "website")
    assert freeze(repo, "v0.1.9").returncode != 0
    assert tree(repo / "website") == before


def test_a_failed_copy_leaves_the_registry_untouched(repo: Path) -> None:
    registry = repo / "website/data/versions.json"
    before = registry.read_bytes()
    (repo / "website/content").chmod(0o500)
    try:
        assert freeze(repo, "v0.1.0").returncode != 0
        assert registry.read_bytes() == before
    finally:
        (repo / "website/content").chmod(0o700)
