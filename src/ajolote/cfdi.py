"""CFDI 4.0 parsing. Input is untrusted."""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from xml.parsers import expat

from ajolote.tax import cents

MAX_BYTES = 5 * 1024 * 1024
# Far above any real invoice; keeps amount x exchange rate within Decimal precision.
MAX_AMOUNT = Decimal("1e12")
MAX_RATE = Decimal("1e6")  # MXN per unit of a foreign currency
INCOME = "I"
PAYMENT = "P"
CREDIT_NOTE = "E"
REPLACEMENT = "04"  # TipoRelacion: replaces a previous document
DEFERRED = "PPD"
KINDS = {"I": "ingreso", "E": "egreso", "P": "pago", "N": "nómina", "T": "traslado"}
ISR = "001"
IVA = "002"
NS = {
    "cfdi": "http://www.sat.gob.mx/cfd/4",
    "tfd": "http://www.sat.gob.mx/TimbreFiscalDigital",
    "pago20": "http://www.sat.gob.mx/Pagos20",
}
UUID_PATTERN = re.compile(r"[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}")

FOREIGN_DOCUMENT = re.compile(r"[0-9]{3}-[0-9]{2}-[0-9]{9}")


class CfdiError(Exception):
    pass


@dataclass(frozen=True)
class Payment:
    """One document paid inside a payment complement (Pagos 2.0)."""

    document_uuid: str
    date: date
    installment: int
    currency: str  # currency of the paid invoice
    paid: Decimal  # in that currency
    mxn_rate: Decimal  # MXN per unit of that currency on the payment date


@dataclass(frozen=True)
class Related:
    relation: str  # TipoRelacion
    uuid: str


@dataclass(frozen=True)
class Invoice:
    uuid: str
    date: datetime
    kind: str
    issuer_rfc: str
    receiver_rfc: str
    receiver_name: str
    currency: str
    exchange_rate: Decimal
    subtotal: Decimal
    discount: Decimal
    iva: Decimal
    isr_retained: Decimal
    iva_retained: Decimal
    total: Decimal
    payment_method: str
    payments: tuple[Payment, ...]
    related: tuple[Related, ...]

    @property
    def income_mxn(self) -> Decimal:
        if self.kind != INCOME:
            return Decimal("0.00")
        return cents((self.subtotal - self.discount) * self.exchange_rate)


def parse_cfdi(data: bytes) -> Invoice:
    root = _parse_xml(data)
    if root.tag != f"{{{NS['cfdi']}}}Comprobante" or root.get("Version") != "4.0":
        raise CfdiError("Este archivo no es una factura electrónica (CFDI 4.0). Descarga el XML original.")

    stamp = root.find("cfdi:Complemento/tfd:TimbreFiscalDigital", NS)
    uuid = (stamp.get("UUID", "") if stamp is not None else "").upper()
    if not UUID_PATTERN.fullmatch(uuid):
        raise CfdiError((
            "La factura no tiene folio fiscal (no está timbrada). Descarga el XML ya "
            "timbrado desde tu sistema de facturación o el portal del SAT."
        ))

    kind = root.get("TipoDeComprobante", "")
    if kind not in KINDS:
        raise CfdiError(f"TipoDeComprobante desconocido: {kind!r}.")

    try:
        # Fecha is local time; an offset would make dates impossible to compare.
        date = datetime.fromisoformat(root.get("Fecha", "")).replace(tzinfo=None)
    except ValueError:
        raise CfdiError("Fecha no válida.") from None

    issuer = root.find("cfdi:Emisor", NS)
    receiver = root.find("cfdi:Receptor", NS)
    if issuer is None or receiver is None:
        raise CfdiError("Falta el emisor o el receptor.")

    currency = _currency(root.get("Moneda", "MXN"), "Moneda")
    exchange_rate = Decimal("1")
    if kind in (INCOME, CREDIT_NOTE) and currency != "MXN":
        exchange_rate = _rate(_positive(root.get("TipoCambio"), "TipoCambio"), "TipoCambio")

    subtotal = _amount(root.get("SubTotal"), "SubTotal")
    discount = _amount(root.get("Descuento", "0"), "Descuento")
    if discount > subtotal:
        raise CfdiError("El descuento supera al subtotal.")

    return Invoice(
        uuid=uuid,
        date=date,
        kind=kind,
        issuer_rfc=issuer.get("Rfc", "").upper(),
        receiver_rfc=receiver.get("Rfc", "").upper(),
        receiver_name=receiver.get("Nombre", ""),
        currency=currency,
        exchange_rate=exchange_rate,
        subtotal=subtotal,
        discount=discount,
        iva=_tax_sum(root, "Traslados/cfdi:Traslado", IVA),
        isr_retained=_tax_sum(root, "Retenciones/cfdi:Retencion", ISR),
        iva_retained=_tax_sum(root, "Retenciones/cfdi:Retencion", IVA),
        total=_amount(root.get("Total"), "Total"),
        payment_method=root.get("MetodoPago", ""),
        payments=_payments(root) if kind == PAYMENT else (),
        related=_related(root),
    )


def _related(root: ET.Element) -> tuple[Related, ...]:
    result = []
    for group in root.findall("cfdi:CfdiRelacionados", NS):
        for node in group.findall("cfdi:CfdiRelacionado", NS):
            uuid = node.get("UUID", "").upper()
            if not UUID_PATTERN.fullmatch(uuid):
                raise CfdiError("CfdiRelacionado no tiene un UUID válido.")
            result.append(Related(group.get("TipoRelacion", ""), uuid))
    return tuple(result)


def _payments(root: ET.Element) -> tuple[Payment, ...]:
    complement = root.find("cfdi:Complemento/pago20:Pagos", NS)
    if complement is None or complement.get("Version") != "2.0":
        raise CfdiError("El comprobante de pago no trae un complemento Pagos 2.0.")
    payments = []
    for node in complement.findall("pago20:Pago", NS):
        try:
            paid_on = datetime.fromisoformat(node.get("FechaPago", "")).date()
        except ValueError:
            raise CfdiError("FechaPago no válida.") from None
        currency = _currency(node.get("MonedaP", ""), "MonedaP")
        rate = Decimal("1")
        if currency != "MXN":
            rate = _rate(_positive(node.get("TipoCambioP"), "TipoCambioP"), "TipoCambioP")
        for document in node.findall("pago20:DoctoRelacionado", NS):
            # Documents identified by a number instead of a fiscal folio are not ours.
            if FOREIGN_DOCUMENT.fullmatch(document.get("IdDocumento", "")):
                continue
            payments.append(_payment(document, paid_on, currency, rate))
    if not payments:
        raise CfdiError("El complemento de pago no relaciona ningún documento.")
    return tuple(payments)


def _payment(node: ET.Element, paid_on: date, currency: str, rate: Decimal) -> Payment:
    uuid = node.get("IdDocumento", "").upper()
    if not UUID_PATTERN.fullmatch(uuid):
        raise CfdiError("IdDocumento no es un UUID válido.")
    installment = node.get("NumParcialidad", "")
    if not re.fullmatch(r"[1-9][0-9]{0,5}", installment):
        raise CfdiError("NumParcialidad falta o no es válido.")
    document_currency = _currency(node.get("MonedaDR", ""), "MonedaDR")
    equivalence = Decimal("1")
    if document_currency != currency or node.get("EquivalenciaDR") is not None:
        equivalence = _positive(node.get("EquivalenciaDR"), "EquivalenciaDR")
    return Payment(
        document_uuid=uuid,
        date=paid_on,
        installment=int(installment),
        currency=document_currency,
        paid=_amount(node.get("ImpPagado"), "ImpPagado"),
        mxn_rate=_rate(rate / equivalence, "EquivalenciaDR"),
    )


def _positive(value: str | None, field: str) -> Decimal:
    amount = _amount(value, field)
    # A tiny rate would overflow later divisions.
    if amount < Decimal("0.000001"):
        raise CfdiError(f"{field} fuera de rango.")
    return amount


def _reject_doctype(*_: object) -> None:
    raise CfdiError("El archivo trae un DTD, algo que una factura nunca usa; no se abre por seguridad.")


def _parse_xml(data: bytes) -> ET.Element:
    if len(data) > MAX_BYTES:
        raise CfdiError("El archivo es demasiado grande para ser un CFDI.")
    try:
        # DTDs enable entity expansion attacks, so refuse them before building a tree.
        scanner = expat.ParserCreate()
        scanner.StartDoctypeDeclHandler = _reject_doctype
        scanner.Parse(data, True)
        return ET.fromstring(data)
    except (expat.ExpatError, ET.ParseError, LookupError, ValueError):
        raise CfdiError(
            "El archivo no es un XML válido o está incompleto. Descarga de nuevo el XML "
            "original (no el PDF)."
        ) from None


def _currency(value: str, field: str) -> str:
    if not re.fullmatch(r"[A-Z]{3}", value):
        raise CfdiError(f"{field} debe ser un código de moneda de tres letras, como MXN.")
    return value


def _amount(value: str | None, field: str) -> Decimal:
    try:
        amount = Decimal(value or "")
    except InvalidOperation:
        raise CfdiError(f"{field} falta o no es un número.") from None
    if not amount.is_finite() or not 0 <= amount < MAX_AMOUNT:
        raise CfdiError(f"{field} fuera de rango.")
    return amount


def _rate(rate: Decimal, field: str) -> Decimal:
    if rate >= MAX_RATE:
        raise CfdiError(f"{field} fuera de rango.")
    return rate


def _tax_sum(root: ET.Element, path: str, tax: str) -> Decimal:
    """Sum comprobante-level taxes; concept-level nodes are deliberately ignored."""
    nodes = root.findall(f"cfdi:Impuestos/cfdi:{path}", NS)
    return sum(
        (
            _amount(node.get("Importe", "0"), "Importe")
            for node in nodes
            if node.get("Impuesto") == tax
        ),
        Decimal("0.00"),
    )
