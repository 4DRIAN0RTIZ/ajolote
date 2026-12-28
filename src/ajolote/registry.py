"""Invoice storage. The XML files are the source of truth; the CSV is derived."""

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from ajolote.cashflow import Ledger, build_ledger
from ajolote.cfdi import INCOME, KINDS, CfdiError, Invoice, parse_cfdi
from ajolote.sheets import to_csv

CSV_HEADER = (
    "UUID",
    "Fecha",
    "Tipo",
    "RFC_Receptor",
    "Nombre_Receptor",
    "Moneda",
    "TipoCambio",
    "Subtotal",
    "Descuento",
    "Ingreso_MXN",
    "IVA",
    "Retencion_ISR",
    "Retencion_IVA",
    "Total",
    "MetodoPago",
    "Fecha_Cobro",
    "Cobrado_MXN",
    "Origen_Cobro",
    "Cancelada",
    "Archivo",
)


@dataclass(frozen=True)
class AddResult:
    invoice: Invoice
    added: bool
    repaired: bool = False
    cancelled: bool = False


class Registry:
    def __init__(self, data_dir: Path, issuer_rfc: str) -> None:
        self.data_dir = data_dir
        self.issuer_rfc = issuer_rfc
        self.xml_dir = data_dir / "xml"
        self.csv_path = data_dir / "facturas.csv"
        # User data that cannot be derived from the XML.
        self.marks_path = data_dir / "cobros.json"
        self.cancellations_path = data_dir / "cancelaciones.json"
        self.filings_path = data_dir / "declaraciones.json"
        # Set when a change was saved but the derived CSV could not be rebuilt.
        self.csv_error: Exception | None = None
        # Stored documents left out by the last read because of their issuer RFC.
        self.foreign_count = 0

    def add(self, data: bytes) -> AddResult:
        invoice = parse_cfdi(data)
        if invoice.issuer_rfc != self.issuer_rfc:
            raise CfdiError(
                "Esta factura la emitió otro RFC, no el de tu configuración (issuer.rfc). "
                "Aquí solo van las facturas que tú emites."
            )

        self.xml_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        target = self.xml_dir / f"{invoice.uuid}.xml"
        added = not target.exists()
        repaired = not added and not _is_readable(target, invoice.uuid)
        if added or repaired:
            write_atomic(target, data)
        # Also rebuilt for duplicates, which repairs a missing or edited CSV.
        self._refresh_csv()
        try:
            cancelled = invoice.uuid in self.cancellations()
        except CfdiError:
            cancelled = False  # already reported through csv_error
        return AddResult(invoice, added, repaired, cancelled)

    def _refresh_csv(self) -> None:
        """Rebuild the CSV after a change that is already saved."""
        try:
            self._write_csv()
        except (OSError, CfdiError, ValueError, ArithmeticError) as error:
            self.csv_error = error

    def invoices(self) -> list[Invoice]:
        result = []
        self.foreign_count = 0
        for path in self.xml_dir.glob("*.xml"):
            try:
                invoice = parse_cfdi(path.read_bytes())
            except CfdiError as error:
                raise CfdiError(
                    f"XML dañado en el registro ({path}): {error} Vuelve a agregar el XML "
                    "original con `ajolote add`."
                ) from None
            if invoice.issuer_rfc == self.issuer_rfc:
                result.append(invoice)
            else:
                self.foreign_count += 1
        return sorted(result, key=lambda item: (item.date, item.uuid))

    def issuer_warning(self) -> str | None:
        """Explain why stored documents are missing from every total, if any are."""
        self.invoices()
        if not self.foreign_count:
            return None
        if self.foreign_count == 1:
            ignored = "1 comprobante guardado se ignora porque su RFC emisor"
        else:
            ignored = f"{self.foreign_count} comprobantes guardados se ignoran porque su RFC emisor"
        return (
            f"{ignored} no es el de tu configuración. Probablemente cambiaste o escribiste "
            "mal issuer.rfc en config.toml."
        )

    def marks(self) -> dict[str, date]:
        return _load_dates(self.marks_path)

    def cancellations(self) -> dict[str, date]:
        return _load_dates(self.cancellations_path)

    def filings(self) -> dict[tuple[int, int], date]:
        result = {}
        for key, value in _load_dates(self.filings_path).items():
            year, _, month = key.partition("-")
            if not (year.isdigit() and month.isdigit() and 1 <= int(month) <= 12):
                raise CfdiError(
                    f"El archivo {self.filings_path} está dañado (mes {key!r}). "
                    "Restaura un respaldo."
                )
            result[int(year), int(month)] = value
        return result

    def mark_paid(self, uuid: str, paid_on: date) -> Invoice:
        uuid = uuid.upper()
        invoices = self.invoices()
        cancelled = self.cancellations()
        invoice = next((item for item in invoices if item.uuid == uuid), None)
        if invoice is None or invoice.kind != INCOME:
            raise CfdiError(
                f"No hay una factura de ingreso registrada con UUID {uuid}. Cópialo de "
                "`ajolote month`."
            )
        if uuid in cancelled:
            raise CfdiError(f"La factura {uuid} está cancelada.")
        if any(
            p.document_uuid == uuid
            for item in invoices
            if item.uuid not in cancelled
            for p in item.payments
        ):
            raise CfdiError(
                f"La factura {uuid} ya tiene complemento de pago; ese complemento manda."
            )
        _save_dates(self.marks_path, self.marks() | {uuid: paid_on})
        self._refresh_csv()
        return invoice

    def unmark_paid(self, uuid: str) -> None:
        uuid = uuid.upper()
        marks = self.marks()
        if marks.pop(uuid, None) is None:
            raise CfdiError(f"La factura {uuid} no tiene marca de cobro.")
        _save_dates(self.marks_path, marks)
        self._refresh_csv()

    def cancel(self, uuid: str, marked_on: date) -> None:
        uuid = uuid.upper()
        if not any(item.uuid == uuid for item in self.invoices()):
            raise CfdiError(
                f"No hay un comprobante registrado con UUID {uuid}. Todos, incluidos los "
                f"complementos (Tipo = pago), están en {self.csv_path}, columna UUID."
            )
        _save_dates(self.cancellations_path, {uuid: marked_on} | self.cancellations())
        self._refresh_csv()

    def undo_cancel(self, uuid: str) -> None:
        uuid = uuid.upper()
        cancelled = self.cancellations()
        if cancelled.pop(uuid, None) is None:
            raise CfdiError(f"El comprobante {uuid} no está marcado como cancelado.")
        _save_dates(self.cancellations_path, cancelled)
        self._refresh_csv()

    def mark_filed(self, period: tuple[int, int], filed_on: date) -> None:
        self._save_filings(self.filings() | {period: filed_on})

    def undo_filed(self, period: tuple[int, int]) -> None:
        filings = self.filings()
        if filings.pop(period, None) is None:
            raise CfdiError("Ese mes no está marcado como presentado.")
        self._save_filings(filings)

    def _save_filings(self, filings: dict[tuple[int, int], date]) -> None:
        self.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        _save_dates(
            self.filings_path,
            {f"{year}-{month:02d}": value for (year, month), value in filings.items()},
        )

    def ledger(self) -> Ledger:
        ledger = build_ledger(self.invoices(), self.marks(), set(self.cancellations()))
        warning = self.issuer_warning()
        if warning:
            ledger.warnings.insert(0, warning)
        return ledger

    def month_income(self, year: int, month: int) -> Decimal:
        return sum(
            (item.income for item in self.ledger().in_month(year, month)),
            Decimal("0.00"),
        )

    def _write_csv(self) -> None:
        rows: list = [CSV_HEADER]
        invoices = self.invoices()
        cancelled = self.cancellations()
        collected: dict[str, list] = {}
        for entry in build_ledger(invoices, self.marks(), set(cancelled)).collections:
            collected.setdefault(entry.invoice.uuid, []).append(entry)
        for item in invoices:
            entries = collected.get(item.uuid, [])
            rows.append(
                (
                    item.uuid,
                    item.date.isoformat(),
                    KINDS[item.kind],
                    item.receiver_rfc,
                    item.receiver_name,
                    item.currency,
                    item.exchange_rate,
                    item.subtotal,
                    item.discount,
                    item.income_mxn,
                    item.iva,
                    item.isr_retained,
                    item.iva_retained,
                    item.total,
                    item.payment_method,
                    # Entries are chronological: the last one is the latest collection.
                    entries[-1].date.isoformat() if entries else "",
                    sum(entry.income for entry in entries) if entries else "",
                    entries[-1].source if entries else "",
                    "sí" if item.uuid in cancelled else "",
                    f"xml/{item.uuid}.xml",
                )
            )
        write_atomic(self.csv_path, to_csv(rows))


def _is_readable(path: Path, uuid: str) -> bool:
    try:
        return parse_cfdi(path.read_bytes()).uuid == uuid
    except CfdiError:
        return False


def _load_dates(path: Path) -> dict[str, date]:
    """User data stored as {key: ISO date}. A damaged file is never overwritten."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {key: date.fromisoformat(value) for key, value in raw.items()}
    except FileNotFoundError:
        return {}
    except (ValueError, TypeError, AttributeError):
        raise CfdiError(
            f"El archivo {path} está dañado. Restaura un respaldo; no se ha modificado."
        ) from None


def _save_dates(path: Path, values: dict[str, date]) -> None:
    content = {key: value.isoformat() for key, value in sorted(values.items())}
    write_atomic(path, json.dumps(content, indent=2).encode("utf-8"))


def write_atomic(path: Path, data: bytes) -> None:
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        _sync_directory(path.parent)
    finally:
        Path(temporary).unlink(missing_ok=True)


def _sync_directory(path: Path) -> None:
    """Make the rename durable where the platform allows it."""
    try:
        descriptor = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass  # some filesystems cannot sync a directory; the file itself is synced
    finally:
        os.close(descriptor)
