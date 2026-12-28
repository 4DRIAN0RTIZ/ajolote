from decimal import Decimal as D

import pytest

from fixtures import ISSUER_RFC, UUID_1, cfdi
from ajolote.cfdi import CfdiError, parse_cfdi


def test_parses_comprobante_level_values():
    invoice = parse_cfdi(cfdi())
    assert invoice.uuid == UUID_1
    assert invoice.issuer_rfc == ISSUER_RFC
    assert invoice.receiver_name == "CLIENTE FICTICIO, SA DE CV"
    assert invoice.iva == D("160.00")  # not the concept-level amount
    assert (invoice.isr_retained, invoice.iva_retained) == (D("12.50"), D("106.67"))
    assert invoice.income_mxn == D("1000.00")


def test_income_subtracts_discount_and_converts_currency():
    data = cfdi(subtotal="100.00", discount="10.00", currency="USD", exchange_rate="18.50")
    assert parse_cfdi(data).income_mxn == D("1665.00")


@pytest.mark.parametrize("kind", ["E", "P", "N", "T"])
def test_non_income_types_contribute_no_income(kind):
    invoice = parse_cfdi(cfdi(kind=kind, currency="XXX" if kind == "P" else "MXN"))
    assert invoice.income_mxn == D("0")


@pytest.mark.parametrize(
    "data",
    [
        b"not xml",
        b"<root/>",
        cfdi(version="3.3"),
        cfdi(uuid="../../etc/passwd"),
        cfdi(kind="Z"),
        cfdi(subtotal="NaN"),
        cfdi(subtotal="-1"),
        cfdi(date="yesterday"),
        cfdi(currency="USD"),
    ],
)
def test_rejects_invalid_documents(data):
    with pytest.raises(CfdiError):
        parse_cfdi(data)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-16"])
def test_rejects_doctype_declarations(encoding):
    text = cfdi().decode().replace('encoding="UTF-8"', f'encoding="{encoding}"')
    head, body = text.split("?>", 1)
    bomb = f'{head}?><!DOCTYPE x [<!ENTITY a "aaaa">]>{body}'
    with pytest.raises(CfdiError, match="DTD"):
        parse_cfdi(bomb.encode(encoding))


def test_rejects_oversized_documents():
    with pytest.raises(CfdiError):
        parse_cfdi(cfdi() + b" " * (6 * 1024 * 1024))
