from datetime import date
from decimal import Decimal as D

from fixtures import UUID_1, UUID_2, cfdi, complement, docto, pago
from ajolote.cashflow import build_ledger
from ajolote.cfdi import parse_cfdi

UUID_3 = "33333333-3333-4333-8333-333333333333"


def ledger(*documents, marks=None):
    return build_ledger([parse_cfdi(item) for item in documents], marks or {})


def summary(result):
    return [(c.date, c.income, c.source) for c in result.collections]


def test_pue_counts_on_invoice_date():
    result = ledger(cfdi(method="PUE"))
    assert summary(result) == [(date(2026, 6, 15), D("1000.00"), "PUE")]
    assert result.pending == []


def test_ppd_is_pending_until_collected():
    result = ledger(cfdi(method="PPD"))
    assert result.collections == []
    assert [(p.invoice.uuid, p.balance) for p in result.pending] == [(UUID_1, D("1040.83"))]


def test_manual_mark_collects_ppd_and_overrides_pue():
    marks = {UUID_1: date(2026, 7, 1)}
    for method in ("PPD", "PUE"):
        result = ledger(cfdi(method=method), marks=marks)
        assert summary(result) == [(date(2026, 7, 1), D("1000.00"), "manual")]
        assert result.pending == []


def test_partial_payments_prorate_everything_and_add_up_exactly():
    result = ledger(
        cfdi(method="PPD"),
        complement(UUID_2, pago(docto(paid="346.94"))),
        complement(
            UUID_3,
            pago(docto(paid="693.89", number="2"), date="2026-08-02T00:00:00"),
        ),
    )
    first, second = result.collections
    assert first.date == date(2026, 7, 5)
    assert (first.income, first.iva) == (D("333.33"), D("53.33"))
    assert (first.isr_retained, first.iva_retained) == (D("4.17"), D("35.56"))
    assert first.income + second.income == D("1000.00")
    assert first.iva + second.iva == D("160.00")
    assert first.isr_retained + second.isr_retained == D("12.50")
    assert first.iva_retained + second.iva_retained == D("106.67")
    assert result.pending == []


def test_partially_paid_ppd_keeps_a_balance():
    result = ledger(cfdi(method="PPD"), complement(UUID_2, pago(docto(paid="40.83"))))
    assert result.pending[0].balance == D("1000.00")


def test_complement_wins_over_manual_mark_and_pue():
    result = ledger(
        cfdi(method="PUE"),
        complement(UUID_2, pago()),
        marks={UUID_1: date(2026, 9, 1)},
    )
    assert summary(result) == [(date(2026, 7, 5), D("1000.00"), "complemento")]
    assert any("marca manual" in warning for warning in result.warnings)


def test_same_installment_in_two_complements_counts_once():
    result = ledger(
        cfdi(method="PPD"),
        complement(UUID_2, pago(docto(paid="500.00"))),
        complement(
            UUID_3,
            pago(docto(paid="500.00"), date="2026-08-01T00:00:00"),
            date="2026-08-02T00:00:00",
        ),
    )
    # the most recently issued complement is kept (it replaces the older one)
    assert [c.date for c in result.collections] == [date(2026, 8, 1)]
    assert any("parcialidad" in warning for warning in result.warnings)


def test_overpayment_never_exceeds_the_invoice():
    result = ledger(
        cfdi(method="PPD"),
        complement(UUID_2, pago()),
        complement(UUID_3, pago(docto(number="2"))),
    )
    assert sum(c.income for c in result.collections) == D("1000.00")
    assert any("excede" in warning for warning in result.warnings)


def test_complement_without_its_invoice_warns():
    result = ledger(complement(UUID_2, pago()))
    assert result.collections == []
    assert any(UUID_1 in warning for warning in result.warnings)


def test_complement_in_another_currency_is_not_applied():
    result = ledger(cfdi(method="PPD"), complement(UUID_2, pago(docto(currency="USD"))))
    assert result.collections == []
    assert any("moneda" in warning for warning in result.warnings)


def test_foreign_invoice_uses_the_rate_of_the_payment():
    result = ledger(
        cfdi(method="PPD", currency="USD", exchange_rate="18.00"),
        complement(
            UUID_2,
            pago(docto(currency="USD"), currency="USD", exchange_rate="20.00"),
        ),
    )
    [collection] = result.collections
    assert (collection.income, collection.iva) == (D("20000.00"), D("3200.00"))


def test_foreign_pue_uses_the_invoice_rate():
    result = ledger(cfdi(currency="USD", exchange_rate="18.00"))
    assert result.collections[0].iva == D("2880.00")


def test_unlinked_credit_note_subtracts_on_its_date_and_warns():
    result = ledger(cfdi(kind="E"))
    assert summary(result) == [(date(2026, 6, 15), D("-1000.00"), "nota de crédito")]
    assert result.pending == []
    assert any("sin factura relacionada" in warning for warning in result.warnings)
