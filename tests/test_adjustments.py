"""Credit notes and cancellations."""

from datetime import date
from decimal import Decimal as D

from fixtures import UUID_1, UUID_2, cfdi, complement, credit_note, docto, pago
from ajolote.cashflow import build_ledger
from ajolote.cfdi import parse_cfdi

UUID_3 = "33333333-3333-4333-8333-333333333333"
UUID_4 = "44444444-4444-4444-8444-444444444444"


def ledger(*documents, marks=None, cancelled=()):
    return build_ledger([parse_cfdi(item) for item in documents], marks or {}, set(cancelled))


def totals(result):
    fields = ("income", "iva", "isr_retained", "iva_retained")
    return tuple(sum((getattr(c, f) for c in result.collections), D("0")) for f in fields)


ZERO = (D("0"),) * 4


def test_note_on_a_collected_invoice_refunds_on_the_note_date():
    result = ledger(cfdi(), credit_note(UUID_3))
    assert [(c.date, c.income, c.source) for c in result.collections] == [
        (date(2026, 6, 15), D("1000.00"), "PUE"),
        (date(2026, 7, 10), D("-1000.00"), "nota de crédito"),
    ]
    assert totals(result) == ZERO
    assert result.warnings == []


def test_note_on_a_pending_ppd_only_lowers_the_balance():
    result = ledger(cfdi(method="PPD"), credit_note(UUID_3, total="40.83", subtotal="40.00"))
    assert result.collections == []
    assert result.pending[0].balance == D("1000.00")


def test_note_beyond_the_balance_refunds_only_the_excess():
    result = ledger(
        cfdi(method="PPD"),
        complement(UUID_2, pago(docto(paid="520.83"))),
        credit_note(UUID_3, subtotal="1000.00", total="1040.83"),
    )
    refund = result.collections[-1]
    # 1040.83 note - 520.00 still unpaid = 520.83 returned
    assert (refund.source, refund.income) == ("nota de crédito", D("-500.40"))
    assert result.pending == []


def test_mark_after_a_note_collects_only_the_net_amount():
    result = ledger(
        cfdi(method="PPD"),
        credit_note(UUID_3, total="520.83", subtotal="500.00", date="2026-06-20T00:00:00"),
        marks={UUID_1: date(2026, 7, 1)},
    )
    [collection] = result.collections
    assert collection.income == D("499.60")  # 1000 * 520.00 / 1040.83
    assert result.pending == []


def test_note_linked_to_an_unregistered_invoice_is_not_applied():
    result = ledger(credit_note(UUID_3, related=(UUID_4,)))
    assert result.collections == []
    assert any(UUID_4 in warning for warning in result.warnings)


def test_note_never_refunds_more_than_was_collected():
    result = ledger(cfdi(), credit_note(UUID_3), credit_note(UUID_4))
    assert totals(result) == ZERO
    assert any("excede" in warning for warning in result.warnings)


def test_cancelled_invoice_disappears_with_its_payments_and_mark():
    result = ledger(
        cfdi(method="PPD"),
        complement(UUID_2, pago()),
        marks={UUID_1: date(2026, 7, 1)},
        cancelled=[UUID_1],
    )
    assert (result.collections, result.pending, result.warnings) == ([], [], [])


def test_cancelled_complement_and_note_are_ignored():
    result = ledger(
        cfdi(method="PPD"), complement(UUID_2, pago()), cancelled=[UUID_2]
    )
    assert result.collections == [] and result.pending[0].balance == D("1040.83")
    result = ledger(cfdi(), credit_note(UUID_3), cancelled=[UUID_3])
    assert totals(result)[0] == D("1000.00")


def test_replacement_invoice_warns_if_the_original_is_not_cancelled():
    documents = cfdi(), cfdi(uuid=UUID_2, related=(UUID_1,), relation="04")
    assert any("sustituye" in warning for warning in ledger(*documents).warnings)
    assert ledger(*documents, cancelled=[UUID_1]).warnings == []
