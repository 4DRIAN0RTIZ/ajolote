import dataclasses
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from fixtures import CONFIG, ISSUER_RFC, UUID_1, UUID_2, cfdi, complement, credit_note, docto, pago
from test_cli import add, env, run  # noqa: F401  (env is a fixture)

from ajolote import cli
from ajolote.cashflow import Ledger, Pending, build_ledger
from ajolote.cfdi import CfdiError, parse_cfdi

ROOT = Path(__file__).parent.parent
UUID_3 = "33333333-3333-4333-8333-333333333333"


@pytest.mark.parametrize("command", [["month"], ["calc", "100"], ["status"], ["export", "2026-06"]])
def test_invoices_from_another_rfc_are_announced(env, capsys, monkeypatch, command):  # noqa: F811
    monkeypatch.chdir(env)
    add(env, capsys, "a.xml", cfdi())
    add(env, capsys, "b.xml", cfdi(uuid=UUID_2))
    config = env / "config.toml"
    config.write_text(CONFIG.replace(ISSUER_RFC, "MISC491214B86"), encoding="utf-8")
    code, out, err = run(capsys, *command)
    assert code == 0
    shown = out + err
    assert "2 comprobantes" in shown and "issuer.rfc" in shown
    assert shown.count("issuer.rfc") == 1


def test_no_rfc_warning_when_everything_matches(env, capsys):  # noqa: F811
    add(env, capsys, "a.xml", cfdi())
    for command in (["month"], ["status"], ["calc", "100"]):
        _, out, err = run(capsys, *command)
        assert "issuer.rfc" not in out + err


def ledger(*documents, cancelled=()):
    return build_ledger([parse_cfdi(item) for item in documents], {}, set(cancelled))


def replacement_note(uuid=UUID_2):
    return credit_note(uuid, related=(UUID_3,), relation="04", date="2026-07-12T00:00:00")


def total(result):
    return sum((c.income for c in result.collections), D("0"))


def test_replacing_a_credit_note_without_cancelling_it_warns():
    documents = [cfdi(), credit_note(UUID_3, subtotal="100.00", total="104.08"), replacement_note()]
    result = ledger(*documents)
    assert any("sustituye" in w and "restando dos veces" in w for w in result.warnings)


def test_a_replacement_note_keeps_the_invoice_of_the_one_it_replaces():
    documents = [cfdi(method="PPD"), credit_note(UUID_3), replacement_note()]
    result = ledger(*documents, cancelled=[UUID_3])
    # The invoice was never collected, so the note only clears its balance.
    assert result.collections == [] and result.pending == [] and result.warnings == []
    assert total(ledger(cfdi(), credit_note(UUID_3), replacement_note(), cancelled=[UUID_3])) == 0


@pytest.mark.parametrize("value", ["mxn", "PESOS", "US$", "\u009b2J", ""])
def test_currency_must_be_a_three_letter_code(value):
    with pytest.raises(CfdiError):
        parse_cfdi(cfdi(currency=value, exchange_rate="18.00"))
    for body in (pago(docto(currency=value)), pago(currency=value)):
        with pytest.raises(CfdiError):
            parse_cfdi(complement(UUID_2, body))


def test_month_output_never_prints_control_characters(capsys):
    invoice = dataclasses.replace(parse_cfdi(cfdi(method="PPD")), currency="U\u009bD")
    pending = Ledger([], [Pending(invoice, D("1"))], [])
    cli._print_month("2026-06", cli.month_summary([]), pending, [])
    assert "\u009b" not in capsys.readouterr().out


def test_workflows_never_skip_ci():
    workflows = ROOT / ".github" / "workflows"
    for path in workflows.glob("*.yml"):
        commands = [
            line for line in path.read_text(encoding="utf-8").splitlines()
            if not line.strip().startswith("#")
        ]
        assert "[skip ci]" not in "\n".join(commands), path.name
    changelog = (workflows / "changelog.yml").read_text(encoding="utf-8")
    assert "paths-ignore:\n      - CHANGELOG.md" in changelog
    assert "workflow_dispatch" in (workflows / "ci.yml").read_text(encoding="utf-8")


def test_license_names_its_holder():
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Copyright (c) 2026 4DRIAN0RTIZ" in text


def test_status_still_lists_deadlines_when_a_stored_xml_is_damaged(env, capsys):  # noqa: F811
    config = env / "config.toml"
    config.write_text(
        CONFIG + '\n[declarations]\nfirst_month = "2026-06"\n', encoding="utf-8"
    )
    add(env, capsys, "a.xml", cfdi())
    next(env.rglob(f"{UUID_1}.xml")).write_text("<broken", encoding="utf-8")
    code, out, err = run(capsys, "status")
    assert code == 0
    assert "2026-06  vence" in out
    assert "XML dañado" in err
