"""The shipped example files and the guide that uses them must keep working."""

import shlex
from datetime import date
from pathlib import Path

import pytest

from ajolote.cli import main

ROOT = Path(__file__).parent.parent
EXAMPLES = sorted((ROOT / "examples").glob("*.xml"))
GUIDE = ROOT / "PRIMEROS_PASOS.md"
TODAY = date(2026, 12, 28)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("AJOLOTE_CONFIG", str(ROOT / "config.example.toml"))
    monkeypatch.setenv("AJOLOTE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_examples_import_and_add_up(env, capsys):
    assert [p.name for p in EXAMPLES] == [
        "1-factura-pue.xml",
        "2-factura-ppd.xml",
        "3-complemento-de-pago.xml",
        "4-nota-de-credito.xml",
    ]
    assert main(["add", *map(str, EXAMPLES)], today=TODAY) == 0
    capsys.readouterr()
    assert main(["month", "2026-11"], today=TODAY) == 0
    out = capsys.readouterr().out
    for amount in ("$19,000.00", "$3,040.00", "$237.50", "$2,026.67", "$1,013.33", "$47.50"):
        assert amount in out
    assert "$10,408.33" in out.split("PPD pendientes")[1]
    assert "Avisos" not in out


def test_examples_say_they_are_fictitious():
    for path in EXAMPLES:
        assert "EJEMPLO FICTICIO" in path.read_text(encoding="utf-8")


def test_every_command_in_the_guide_runs(env, capsys):
    lines = [
        line.split("#")[0].strip()
        for line in GUIDE.read_text(encoding="utf-8").splitlines()
        if line.startswith("ajolote ")
    ]
    assert len(lines) >= 6
    for line in lines:
        argv = [
            str(ROOT / word) if word.startswith("examples/") else word
            for word in shlex.split(line)[1:]
        ]
        if any("*" in word for word in argv):
            argv = [argv[0], *map(str, EXAMPLES)]
        assert main(argv, today=TODAY) == 0, line
