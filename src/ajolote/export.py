"""Monthly totals and the tables handed to an accountant. No I/O."""

from decimal import Decimal

from ajolote.cashflow import Collection, Ledger
from ajolote.cfdi import KINDS
from ajolote.tax import MonthSummary, summarize

ZERO = Decimal("0.00")
NOTICE = "Estimación sin IVA acreditable; no sustituye a tu contador."

Table = list[list[object]]


def month_summary(entries: list[Collection]) -> MonthSummary:
    return summarize(
        sum((e.income for e in entries), ZERO),
        sum((e.iva for e in entries), ZERO),
        sum((e.isr_retained for e in entries), ZERO),
        sum((e.iva_retained for e in entries), ZERO),
    )


def build_package(period: str, entries: list[Collection], ledger: Ledger) -> dict[str, Table]:
    """File name to rows, header included."""
    return {
        "resumen.csv": _summary(period, month_summary(entries), ledger),
        "facturas.csv": _documents(entries),
        "cobros.csv": _collections(entries),
        "retenciones.csv": _retentions(entries),
        "pendientes.csv": _pending(ledger),
    }


def _summary(period: str, summary: MonthSummary, ledger: Ledger) -> Table:
    rows: Table = [
        ["Concepto", "Valor"],
        ["Mes (por fecha de cobro)", period],
        ["Ingreso cobrado", summary.income],
        ["IVA cobrado", summary.iva],
        ["Tasa ISR RESICO", summary.rate],
        ["ISR que genera", summary.isr],
        ["Retención de ISR", summary.isr_retained],
        ["Retención de IVA", summary.iva_retained],
        ["ISR estimado a pagar", summary.isr_to_pay],
        ["IVA estimado a pagar", summary.iva_to_pay],
        ["ISR retenido de más", summary.isr_surplus],
        ["IVA retenido de más", summary.iva_surplus],
        ["Nota", NOTICE],
    ]
    rows.extend(["Aviso", warning] for warning in ledger.warnings)
    return rows


def _documents(entries: list[Collection]) -> Table:
    rows: Table = [
        [
            "UUID",
            "Fecha",
            "Tipo",
            "RFC_Receptor",
            "Nombre_Receptor",
            "Moneda",
            "TipoCambio",
            "Subtotal",
            "Descuento",
            "IVA",
            "Retencion_ISR",
            "Retencion_IVA",
            "Total",
            "MetodoPago",
        ]
    ]
    documents = {e.invoice.uuid: e.invoice for e in entries}
    for item in sorted(documents.values(), key=lambda d: (d.date, d.uuid)):
        rows.append(
            [
                item.uuid,
                item.date.isoformat(),
                KINDS[item.kind],
                item.receiver_rfc,
                item.receiver_name,
                item.currency,
                item.exchange_rate,
                item.subtotal,
                item.discount,
                item.iva,
                item.isr_retained,
                item.iva_retained,
                item.total,
                item.payment_method,
            ]
        )
    return rows


def _collections(entries: list[Collection]) -> Table:
    header = [
        "Fecha_Cobro",
        "UUID",
        "Nombre_Receptor",
        "Origen",
        "Ingreso_MXN",
        "IVA_MXN",
        "Retencion_ISR_MXN",
        "Retencion_IVA_MXN",
    ]
    return [header] + [
        [
            e.date.isoformat(),
            e.invoice.uuid,
            e.invoice.receiver_name,
            e.source,
            e.income,
            e.iva,
            e.isr_retained,
            e.iva_retained,
        ]
        for e in entries
    ]


def _retentions(entries: list[Collection]) -> Table:
    """Totals per client, to compare with the retention certificates they issue."""
    totals: dict[str, list] = {}
    for e in entries:
        row = totals.setdefault(
            e.invoice.receiver_rfc,
            [e.invoice.receiver_rfc, e.invoice.receiver_name, ZERO, ZERO],
        )
        row[2] += e.isr_retained
        row[3] += e.iva_retained
    header = ["RFC_Receptor", "Nombre_Receptor", "Retencion_ISR", "Retencion_IVA"]
    return [header] + [row for _, row in sorted(totals.items()) if row[2] or row[3]]


def _pending(ledger: Ledger) -> Table:
    header = ["UUID", "Fecha", "Nombre_Receptor", "Moneda", "Saldo"]
    return [header] + [
        [
            p.invoice.uuid,
            p.invoice.date.date().isoformat(),
            p.invoice.receiver_name,
            p.invoice.currency,
            p.balance,
        ]
        for p in ledger.pending
    ]
