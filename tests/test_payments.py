"""Parsing of payment method and Pagos 2.0 complements."""

from datetime import date
from decimal import Decimal as D

import pytest

from fixtures import UUID_1, UUID_2, cfdi, complement, docto, pago, pagos
from ajolote.cfdi import CfdiError, parse_cfdi


def test_reads_payment_method():
    assert parse_cfdi(cfdi(method="PPD")).payment_method == "PPD"


def test_reads_every_related_document_of_a_complement():
    data = complement(
        UUID_2,
        pago(docto(paid="500.00"), docto(uuid=UUID_2.replace("2", "3"), paid="1.00")),
        pago(docto(paid="540.83", number="2"), date="2026-08-01T00:00:00"),
    )
    payments = parse_cfdi(data).payments
    assert [(p.document_uuid, p.date, p.paid, p.installment) for p in payments] == [
        (UUID_1, date(2026, 7, 5), D("500.00"), 1),
        (UUID_2.replace("2", "3"), date(2026, 7, 5), D("1.00"), 1),
        (UUID_1, date(2026, 8, 1), D("540.83"), 2),
    ]
    assert payments[0].mxn_rate == D("1")


def test_exchange_rate_of_the_payment_uses_equivalence():
    data = complement(
        UUID_2,
        pago(docto(currency="USD", equivalence="1"), currency="USD", exchange_rate="19.00"),
    )
    assert parse_cfdi(data).payments[0].mxn_rate == D("19.00")


@pytest.mark.parametrize(
    "body",
    [
        "<nothing/>",
        pagos(pago(), version="1.0"),
        pagos(),
        pagos(pago(docto(uuid="nope"))),
        pagos(pago(docto(paid="-1"))),
        pagos(pago(docto(number="x"))),
        pagos(pago(docto(equivalence="0"))),
        pagos(pago(date="soon")),
    ],
)
def test_rejects_invalid_complements(body):
    with pytest.raises(CfdiError):
        parse_cfdi(cfdi(kind="P", currency="XXX", complement=body))


def test_reads_related_documents():
    invoice = parse_cfdi(cfdi(kind="E", related=(UUID_2.lower(),), relation="03"))
    assert [(r.relation, r.uuid) for r in invoice.related] == [("03", UUID_2)]


def test_rejects_invalid_related_uuid():
    with pytest.raises(CfdiError):
        parse_cfdi(cfdi(kind="E", related=("nope",)))


def test_credit_note_in_foreign_currency_needs_a_rate():
    with pytest.raises(CfdiError):
        parse_cfdi(cfdi(kind="E", currency="USD"))


def test_documents_without_a_fiscal_folio_are_skipped():
    # The official XSD also allows a foreign or pre-CFDI document number.
    data = complement(UUID_2, pago(docto(uuid="123-45-123456789"), docto()))
    assert [p.document_uuid for p in parse_cfdi(data).payments] == [UUID_1]
