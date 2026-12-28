"""Regressions found in review."""

import json
from datetime import date
from pathlib import Path

import pytest

from fixtures import UUID_1, UUID_2, cfdi, complement, docto, pago
from test_cli import TODAY, add, env, run  # noqa: F401  (env is a fixture)

from ajolote import cli, registry
from ajolote.cfdi import CfdiError, parse_cfdi

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize(
    "data",
    [
        cfdi(subtotal="999999999999999", currency="USD", exchange_rate="999999999999999"),
        cfdi(subtotal="1000000000000"),
        cfdi(currency="USD", exchange_rate="1000000"),
        complement(UUID_2, pago(docto(currency="USD", equivalence="0.000001"))),
        complement(
            UUID_2, pago(docto(currency="USD"), currency="USD", exchange_rate="100000000")
        ),
    ],
)
def test_extreme_amounts_are_rejected_before_storing(env, capsys, data):  # noqa: F811
    with pytest.raises(CfdiError):
        parse_cfdi(data)
    (env / "x.xml").write_bytes(data)
    assert run(capsys, "add", str(env / "x.xml"))[0] == 1
    assert not list((env / "data").glob("xml/*.xml"))


def test_timezone_in_dates_keeps_local_time_and_does_not_crash(env, capsys):  # noqa: F811
    aware = cfdi(date="2026-06-30T23:30:00-06:00")
    assert parse_cfdi(aware).date.tzinfo is None
    assert parse_cfdi(aware).date.date() == date(2026, 6, 30)
    add(env, capsys, "a.xml", aware)
    add(env, capsys, "b.xml", cfdi(uuid=UUID_2))
    assert run(capsys, "month")[0] == 0


def test_export_over_the_limit_leaves_no_folder(env, capsys):  # noqa: F811
    add(env, capsys, "a.xml", cfdi(subtotal="4000000.00"))
    target = env / "nested" / "package"
    assert run(capsys, "export", "2026-06", "--output", str(target))[0] == 1
    assert not (env / "nested").exists()


def test_export_write_failure_leaves_nothing_behind(env, capsys, monkeypatch):  # noqa: F811
    add(env, capsys, "a.xml", cfdi())
    real = cli.write_atomic
    calls = []

    def fail_on_second(path, data):
        calls.append(path)
        if len(calls) == 2:
            raise OSError("disk full")
        real(path, data)

    monkeypatch.setattr(cli, "write_atomic", fail_on_second)
    (env / "out").mkdir()
    assert run(capsys, "export", "2026-06", "--output", str(env / "out" / "package"))[0] == 1
    assert list((env / "out").iterdir()) == []


def break_csv(env):  # noqa: F811
    path = env / "data" / "facturas.csv"
    path.unlink(missing_ok=True)
    path.mkdir(parents=True)


def test_csv_failure_after_add_still_reports_success(env, capsys):  # noqa: F811
    break_csv(env)
    (env / "a.xml").write_bytes(cfdi())
    code, out, err = run(capsys, "add", str(env / "a.xml"))
    assert code == 0 and "Registrada" in out
    assert "se guardó" in err and "facturas.csv" in err


@pytest.mark.parametrize(
    "setup, argv, confirmation",
    [
        ([], ["paid", UUID_1], "Cobro registrado"),
        ([["paid", UUID_1]], ["paid", UUID_1, "--undo"], "retirad"),
        ([], ["cancel", UUID_1], "Marcado como cancelado"),
        ([["cancel", UUID_1]], ["cancel", UUID_1, "--undo"], "retirada"),
    ],
)
def test_csv_failure_after_a_change_still_reports_success(
    env, capsys, setup, argv, confirmation  # noqa: F811
):
    add(env, capsys, "a.xml", cfdi(method="PPD"))
    for command in setup:
        run(capsys, *command)
    break_csv(env)
    code, out, err = run(capsys, *argv)
    assert code == 0 and confirmation in out
    assert "se guardó" in err


def test_damaged_cancellations_after_add_still_says_it_was_saved(env, capsys):  # noqa: F811
    (env / "data").mkdir()
    (env / "data" / "cancelaciones.json").write_text("{", encoding="utf-8")
    (env / "a.xml").write_bytes(cfdi())
    code, out, err = run(capsys, "add", str(env / "a.xml"))
    assert code == 0 and "Registrada" in out and "se guardó" in err


def test_adding_the_original_again_repairs_a_damaged_copy(env, capsys):  # noqa: F811
    add(env, capsys, "a.xml", cfdi())
    stored = env / "data" / "xml" / f"{UUID_1}.xml"
    stored.write_bytes(cfdi()[:200])
    assert "Vuelve a agregar" in run(capsys, "month")[2]
    code, out, _ = run(capsys, "add", str(env / "a.xml"))
    assert code == 0 and "Reparada" in out
    assert stored.read_bytes() == cfdi()
    assert run(capsys, "month")[0] == 0


def test_paid_can_be_undone(env, capsys):  # noqa: F811
    add(env, capsys, "a.xml", cfdi(method="PPD"))
    run(capsys, "paid", UUID_1)
    assert run(capsys, "paid", UUID_1.lower(), "--undo")[0] == 0
    assert json.loads((env / "data" / "cobros.json").read_text()) == {}
    assert UUID_1 in run(capsys, "month")[1].split("PPD pendientes")[1]
    code, _, err = run(capsys, "paid", UUID_1, "--undo")
    assert code == 1 and "no tiene marca" in err


def test_paid_undo_and_date_cannot_be_combined():
    with pytest.raises(SystemExit):
        cli.main(["paid", UUID_1, "--undo", "--date", "2026-06-01"], today=TODAY)


def test_unknown_uuid_for_cancel_says_where_complements_are_listed(env, capsys):  # noqa: F811
    code, _, err = run(capsys, "cancel", UUID_1)
    assert code == 1
    assert str(env / "data" / "facturas.csv") in err and "pago" in err


def test_ppd_note_says_it_does_not_count_yet(env, capsys):  # noqa: F811
    (env / "a.xml").write_bytes(cfdi(method="PPD"))
    assert "[PPD: no suma hasta que se cobre]" in run(capsys, "add", str(env / "a.xml"))[1]


def test_atomic_writes_reach_the_disk(tmp_path, monkeypatch):
    synced = []
    monkeypatch.setattr(registry.os, "fsync", synced.append)
    registry.write_atomic(tmp_path / "file", b"data")
    assert len(synced) >= 1
    assert (tmp_path / "file").read_bytes() == b"data"


def test_published_files_do_not_point_to_local_tooling():
    names = [".gitignore", "README.md", "PRIMEROS_PASOS.md", "REVISION_CONTADOR.md",
             "config.example.toml", "feature_list.json"]
    for name in names:
        text = (ROOT / name).read_text(encoding="utf-8")
        for reference in ("HARNESS", "require_green_init"):
            assert reference not in text, (name, reference)


def test_documentation_matches_the_commands():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "cp -i config.example.toml" in readme
    assert "borra su línea" not in readme and "--undo" in readme
    assert "\najolote paid " in (ROOT / "PRIMEROS_PASOS.md").read_text(encoding="utf-8")
    example = (ROOT / "config.example.toml").read_text(encoding="utf-8")
    assert "\nrfc = " in example.split("[clients")[0]
    assert "\nrfc = " not in "[clients" + example.split("[clients", 1)[1]
