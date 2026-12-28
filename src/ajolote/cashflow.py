"""When and how much of each invoice was collected. No I/O.

Cancelled documents are dropped first. Precedence per invoice:
1. Payment complements (fiscal documents).
2. A manual mark made by the user.
3. The invoice date, unless the payment method is PPD.

A credit note first lowers what is still unpaid; only the rest is money returned,
which is subtracted on the date of the note.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ajolote.cfdi import CREDIT_NOTE, DEFERRED, INCOME, REPLACEMENT, Invoice, Payment
from ajolote.tax import cents

ZERO = Decimal("0.00")
NOTE_SOURCE = "nota de crédito"
# Order of events that happen on the same day.
_PUE, _NOTE, _MARK = range(3)


@dataclass(frozen=True)
class Collection:
    invoice: Invoice  # the credit note itself for a refund
    date: date
    income: Decimal  # every amount is in MXN, negative for refunds
    iva: Decimal
    isr_retained: Decimal
    iva_retained: Decimal
    source: str


@dataclass(frozen=True)
class Pending:
    invoice: Invoice
    balance: Decimal  # in the invoice currency


@dataclass(frozen=True)
class Ledger:
    collections: list[Collection]
    pending: list[Pending]
    warnings: list[str]

    def in_month(self, year: int, month: int) -> list[Collection]:
        return [c for c in self.collections if (c.date.year, c.date.month) == (year, month)]


@dataclass
class _Balance:
    invoice: Invoice
    unpaid: Decimal
    collected: Decimal = ZERO  # net of what was already refunded


def build_ledger(
    invoices: list[Invoice],
    marks: dict[str, date],
    cancelled: frozenset[str] | set[str] = frozenset(),
) -> Ledger:
    warnings: list[str] = []
    active = [item for item in invoices if item.uuid not in cancelled]
    documents = {item.uuid: item for item in invoices}
    payments = _payments_by_document(active, warnings)
    collections: list[Collection] = []
    balances: dict[str, _Balance] = {}
    events: list[tuple[date, int, str, Invoice]] = []

    for invoice in active:
        if invoice.kind == CREDIT_NOTE:
            _check_replacement(invoice, active, warnings)
            events.append((invoice.date.date(), _NOTE, invoice.uuid, invoice))
        if invoice.kind != INCOME:
            continue
        _check_replacement(invoice, active, warnings)
        balance = balances[invoice.uuid] = _Balance(invoice, invoice.total)
        applied = []
        for payment in payments.pop(invoice.uuid, []):
            if payment.currency != invoice.currency or not invoice.total:
                warnings.append(
                    f"Complemento no aplicado a {invoice.uuid}: moneda o total no coinciden."
                )
            else:
                applied.append(payment)

        mark = marks.get(invoice.uuid)
        if applied:
            if mark:
                warnings.append(
                    f"Se ignora la marca manual de {invoice.uuid}: tiene complemento de pago."
                )
            balance.unpaid = _apply(invoice, applied, collections, warnings)
            balance.collected = invoice.total - balance.unpaid
        elif mark:
            events.append((mark, _MARK, invoice.uuid, invoice))
        elif invoice.payment_method != DEFERRED:
            events.append((invoice.date.date(), _PUE, invoice.uuid, invoice))

    for when, kind, _, document in sorted(events, key=lambda event: event[:3]):
        if kind == _NOTE:
            related = _noted_documents(document, documents)
            _apply_note(document, related, balances, cancelled, collections, warnings)
            continue
        balance = balances[document.uuid]
        source = "manual" if kind == _MARK else "PUE"
        collections.append(_portion(document, balance.unpaid, when, source))
        balance.collected += balance.unpaid
        balance.unpaid = ZERO

    for uuid in sorted(set(payments) - set(cancelled)):
        warnings.append(
            f"Hay un complemento de pago de {uuid}, pero esa factura no está registrada: "
            "su cobro no se está sumando."
        )
    collections.sort(key=lambda c: (c.date, c.invoice.uuid))
    pending = [Pending(b.invoice, b.unpaid) for b in balances.values() if b.unpaid > 0]
    return Ledger(collections, pending, warnings)


def _check_replacement(invoice: Invoice, active: list[Invoice], warnings: list[str]) -> None:
    replaced = {r.uuid for r in invoice.related if r.relation == REPLACEMENT}
    label, effect = "La factura", "sumando"
    if invoice.kind == CREDIT_NOTE:
        label, effect = "La nota de crédito", "restando"
    for other in active:
        if other.kind == invoice.kind and other.uuid in replaced:
            warnings.append(
                f"{label} {invoice.uuid} sustituye a {other.uuid}, que no está marcada "
                f"como cancelada: podrías estar {effect} dos veces."
            )


def _noted_documents(note: Invoice, documents: dict[str, Invoice]) -> list[str]:
    """Invoices a credit note refers to.

    A replacement note that only names the note it replaces inherits its invoices.
    """
    seen = set()
    current = [note]
    while current:
        related = [r.uuid for item in current for r in item.related if r.relation != REPLACEMENT]
        if related:
            return list(dict.fromkeys(related))
        seen.update(item.uuid for item in current)
        current = [
            documents[r.uuid]
            for item in current
            for r in item.related
            if r.uuid in documents
            and r.uuid not in seen
            and documents[r.uuid].kind == CREDIT_NOTE
        ]
    return []


def _apply_note(
    note: Invoice,
    related: list[str],
    balances: dict[str, _Balance],
    cancelled: frozenset[str] | set[str],
    collections: list[Collection],
    warnings: list[str],
) -> None:
    if not related:
        warnings.append(
            f"Nota de crédito {note.uuid} sin factura relacionada: se resta completa en su fecha."
        )
        refund = note.total
    else:
        targets = []
        for uuid in related:
            balance = balances.get(uuid)
            if balance and balance.invoice.currency == note.currency:
                targets.append(balance)
            elif uuid not in cancelled:
                warnings.append(
                    f"Nota de crédito {note.uuid} no aplicada a {uuid}: la factura no está "
                    "registrada o usa otra moneda."
                )
        if not targets:
            return
        remaining = note.total
        for balance in targets:
            discount = min(remaining, balance.unpaid)
            balance.unpaid -= discount
            remaining -= discount
        refund = ZERO
        for balance in targets:
            returned = min(remaining, balance.collected)
            balance.collected -= returned
            remaining -= returned
            refund += returned
        if remaining > 0:
            warnings.append(
                f"La nota de crédito {note.uuid} excede lo facturado; el sobrante se ignora."
            )
    if refund > 0:
        collections.append(_portion(note, -refund, note.date.date(), NOTE_SOURCE))


def _portion(invoice: Invoice, amount: Decimal, when: date, source: str) -> Collection:
    """The share of a document that corresponds to `amount` of its total."""

    def share(value: Decimal) -> Decimal:
        if abs(amount) != invoice.total:
            value = cents(value * abs(amount) / invoice.total)
        value = cents(value * invoice.exchange_rate)
        return -value if amount < 0 else value

    return Collection(
        invoice=invoice,
        date=when,
        income=share(invoice.subtotal - invoice.discount),
        iva=share(invoice.iva),
        isr_retained=share(invoice.isr_retained),
        iva_retained=share(invoice.iva_retained),
        source=source,
    )


def _payments_by_document(
    invoices: list[Invoice], warnings: list[str]
) -> dict[str, list[Payment]]:
    """Group payments, keeping a single one per invoice and installment number."""
    unique: dict[tuple[str, int], Payment] = {}
    # Oldest first, so a later (replacement) complement overwrites the earlier one.
    for complement in sorted(invoices, key=lambda item: (item.date, item.uuid)):
        for payment in complement.payments:
            key = (payment.document_uuid, payment.installment)
            if key in unique:
                warnings.append(
                    f"La parcialidad {payment.installment} de {payment.document_uuid} viene en "
                    "más de un complemento: se cuenta solo el más reciente."
                )
            unique[key] = payment
    grouped: dict[str, list[Payment]] = {}
    for payment in unique.values():
        grouped.setdefault(payment.document_uuid, []).append(payment)
    return grouped


def _apply(
    invoice: Invoice,
    payments: list[Payment],
    collections: list[Collection],
    warnings: list[str],
) -> Decimal:
    """Prorate each payment over the invoice and return the unpaid balance."""
    paid = ZERO
    for payment in sorted(payments, key=lambda p: (p.date, p.installment)):
        after = paid + payment.paid
        if after > invoice.total:
            warnings.append(f"Lo pagado de {invoice.uuid} excede su total; se toma el total.")
            after = invoice.total

        # Rounding the running total, not each part, makes the parts add up exactly.
        def share(amount: Decimal) -> Decimal:
            part = cents(amount * after / invoice.total) - cents(amount * paid / invoice.total)
            return cents(part * payment.mxn_rate)

        if after > paid:
            collections.append(
                Collection(
                    invoice=invoice,
                    date=payment.date,
                    income=share(invoice.subtotal - invoice.discount),
                    iva=share(invoice.iva),
                    isr_retained=share(invoice.isr_retained),
                    iva_retained=share(invoice.iva_retained),
                    source="complemento",
                )
            )
        paid = after
    return invoice.total - paid
