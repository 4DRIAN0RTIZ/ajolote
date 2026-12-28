from datetime import date

import pytest

from fixtures import CONFIG, UUID_1, UUID_2, cfdi, credit_note
from ajolote.cli import main

TODAY = date(2026, 6, 20)


@pytest.fixture
def env(tmp_path, monkeypatch):
    config = tmp_path / "config.toml"
    config.write_text(CONFIG, encoding="utf-8")
    monkeypatch.setenv("AJOLOTE_CONFIG", str(config))
    monkeypatch.setenv("AJOLOTE_DATA_DIR", str(tmp_path / "data"))
    return tmp_path


def run(capsys, *argv):
    code = main(list(argv), today=TODAY)
    out, err = capsys.readouterr()
    return code, out, err


def test_calc_shows_totals_with_client_retentions(env, capsys):
    code, out, _ = run(capsys, "calc", "10000", "--client", "acme")
    assert code == 0
    assert "$10,408.33" in out  # total to charge
    assert "$533.33" in out  # set aside


def test_calc_reads_accumulated_income_from_registry(env, capsys):
    xml = env / "a.xml"
    xml.write_bytes(cfdi(subtotal="30000.00"))
    run(capsys, "add", str(xml))
    code, out, _ = run(capsys, "calc", "1000")
    assert code == 0
    assert "$30,000.00" in out
    assert "1.1%" in out


def test_explicit_accumulated_wins_and_needs_no_config(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AJOLOTE_CONFIG", str(tmp_path / "absent.toml"))
    code, out, _ = run(capsys, "calc", "1000", "--accumulated", "60000")
    assert code == 0
    assert "1.5%" in out


@pytest.mark.parametrize("value", ["0", "-5", "abc", "1,000", "1e9", "10.001"])
def test_calc_rejects_bad_amounts(env, capsys, value):
    with pytest.raises(SystemExit) as error:
        main(["calc", value], today=TODAY)
    assert error.value.code == 2


def test_unknown_client_fails_with_message(env, capsys):
    code, _, err = run(capsys, "calc", "1000", "--client", "nobody")
    assert code == 1
    assert "nobody" in err


def test_calc_above_resico_limit_fails_cleanly(env, capsys):
    code, _, err = run(capsys, "calc", "4000000")
    assert code == 1
    assert "3,500,000" in err


def test_add_reports_each_file_and_fails_if_any_fails(env, capsys):
    good = env / "good.xml"
    good.write_bytes(cfdi())
    other = env / "other.xml"
    other.write_bytes(cfdi(uuid=UUID_2, issuer="MISC491214B86"))
    note = env / "note.xml"
    note.write_bytes(cfdi(uuid=UUID_2, kind="N"))
    code, out, err = run(capsys, "add", str(good), str(other), str(good), str(note), "nope.xml")
    assert code == 1
    assert "Registrada" in out and "Duplicada" in out and "no suma" in out
    assert "other.xml" in err and "nope.xml" in err


def test_add_without_config_fails_with_hint(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AJOLOTE_CONFIG", str(tmp_path / "absent.toml"))
    code, _, err = run(capsys, "add", "a.xml")
    assert code == 1
    assert "config.example.toml" in err


def test_default_paths_follow_xdg(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AJOLOTE_CONFIG", raising=False)
    monkeypatch.delenv("AJOLOTE_DATA_DIR", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    (tmp_path / "cfg" / "ajolote").mkdir(parents=True)
    (tmp_path / "cfg" / "ajolote" / "config.toml").write_text(CONFIG, encoding="utf-8")
    (tmp_path / "a.xml").write_bytes(cfdi())
    assert run(capsys, "add", str(tmp_path / "a.xml"))[0] == 0
    assert (tmp_path / "share" / "ajolote" / "facturas.csv").is_file()


def add(env, capsys, name, data):
    path = env / name
    path.write_bytes(data)
    assert run(capsys, "add", str(path))[0] == 0


def test_calc_accumulates_by_collection_date(env, capsys):
    add(env, capsys, "a.xml", cfdi(subtotal="30000.00", method="PPD"))
    assert "$30,000.00" not in run(capsys, "calc", "1000")[1]
    assert run(capsys, "paid", UUID_1)[0] == 0  # defaults to today
    assert "$30,000.00" in run(capsys, "calc", "1000")[1]


def test_month_summary(env, capsys):
    add(env, capsys, "a.xml", cfdi(subtotal="30000.00"))
    add(env, capsys, "b.xml", cfdi(uuid=UUID_2, method="PPD"))
    code, out, _ = run(capsys, "month")
    assert code == 0
    assert "2026-06" in out
    assert "$30,000.00" in out and "1.1%" in out and "$330.00" in out
    assert "$12.50" in out and "$106.67" in out  # retentions from the XML
    assert "$317.50" in out  # ISR to pay
    assert "$53.33" in out  # IVA to pay
    collected, pending = out.split("PPD pendientes")
    assert UUID_1 in collected and UUID_2 in pending
    assert "IVA acreditable" in out


def test_month_accepts_a_past_or_empty_month(env, capsys):
    add(env, capsys, "a.xml", cfdi())
    code, out, _ = run(capsys, "month", "2025-01")
    assert code == 0 and UUID_1 not in out and "$0.00" in out


@pytest.mark.parametrize(
    "argv",
    [
        ["month", "2026-13"],
        ["month", "junio"],
        ["paid", UUID_1, "--date", "02/07/2026"],
        ["paid", UUID_1, "--date", "2026-06-21"],  # in the future
    ],
)
def test_bad_month_or_date_is_rejected(env, capsys, argv):
    add(env, capsys, "a.xml", cfdi())
    with pytest.raises(SystemExit) as error:
        main(argv, today=TODAY)
    assert error.value.code == 2


def test_paid_unknown_uuid_fails(env, capsys):
    code, _, err = run(capsys, "paid", UUID_2)
    assert code == 1 and UUID_2 in err


def test_names_cannot_inject_terminal_controls(env, capsys):
    add(env, capsys, "a.xml", cfdi(receiver_name="CLIENTE\u009b2J"))
    assert "\u009b" not in run(capsys, "month")[1]


def test_cancel_excludes_everywhere_and_undo_restores(env, capsys):
    add(env, capsys, "a.xml", cfdi(subtotal="30000.00"))
    assert run(capsys, "cancel", UUID_1)[0] == 0
    assert "$30,000.00" not in run(capsys, "month")[1]
    assert "$30,000.00" not in run(capsys, "calc", "1000")[1]
    assert run(capsys, "cancel", UUID_1, "--undo")[0] == 0
    assert "$30,000.00" in run(capsys, "month")[1]


def test_month_never_estimates_on_negative_income(env, capsys):
    add(env, capsys, "a.xml", cfdi(date="2026-05-01T00:00:00"))
    add(env, capsys, "n.xml", credit_note(UUID_2, date="2026-06-10T00:00:00"))
    code, out, _ = run(capsys, "month")
    assert code == 0
    assert "-$1,000.00" in out and "superan lo cobrado" in out
    assert "Sin cliente" in run(capsys, "calc", "1000")[1]


def test_status_lists_months_with_estimated_due_dates(env, capsys):
    add(env, capsys, "a.xml", cfdi(date="2026-04-10T00:00:00"))
    assert run(capsys, "filed", "2026-04", "--date", "2026-05-10")[0] == 0
    code, out, _ = run(capsys, "status")
    assert code == 0
    lines = {line.split()[0]: line for line in out.splitlines() if line.startswith("  2026-")}
    # The test RFC has 9 as sixth digit: five extra business days.
    assert "presentada el 2026-05-10" in lines["2026-04"]
    assert "2026-06-24" in lines["2026-05"] and "faltan 4" in lines["2026-05"]
    assert "en curso" in lines["2026-06"]
    assert "estimad" in out


def test_status_reports_overdue_and_undo(env, capsys):
    add(env, capsys, "a.xml", cfdi(date="2026-04-10T00:00:00"))
    assert "vencida hace" in run(capsys, "status")[1]
    run(capsys, "filed", "2026-04")
    assert "presentada el 2026-06-20" in run(capsys, "status")[1]
    assert run(capsys, "filed", "2026-04", "--undo")[0] == 0
    assert "presentada el" not in run(capsys, "status")[1]


def test_status_starts_at_the_configured_month(env, capsys):
    config = env / "config.toml"
    config.write_text(CONFIG + '\n[declarations]\nfirst_month = "2026-05"\n', encoding="utf-8")
    out = run(capsys, "status")[1]
    assert "2026-05" in out and "2026-04" not in out


def test_status_without_data_explains(env, capsys):
    code, out, _ = run(capsys, "status")
    assert code == 0 and "first_month" in out


@pytest.mark.parametrize(
    "argv",
    [["filed", "2026-06"], ["filed", "2026-05", "--date", "2026-05-31"],
     ["filed", "2026-05", "--date", "2026-06-21"]],
)
def test_filed_rejects_impossible_dates(env, capsys, argv):
    with pytest.raises(SystemExit) as error:
        main(argv, today=TODAY)
    assert error.value.code == 2
