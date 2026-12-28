"""Command line adapter: argument parsing and Spanish output."""

import argparse
import os
import re
import shutil
import sys
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from ajolote.cashflow import Ledger
from ajolote.cfdi import (
    CREDIT_NOTE,
    DEFERRED,
    INCOME,
    KINDS,
    MAX_BYTES,
    PAYMENT,
    CfdiError,
    Invoice,
)
from ajolote.config import Config, ConfigError, load_config
from ajolote.deadlines import Status, next_month, statuses
from ajolote.export import NOTICE, build_package, month_summary
from ajolote.registry import Registry, write_atomic
from ajolote.sheets import to_csv
from ajolote.tax import Calculation, MonthSummary, calculate

AMOUNT_PATTERN = re.compile(r"\d{1,12}(\.\d{1,2})?")


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    today = today or date.today()
    if args.command == "paid" and args.date and args.date > today:
        parser.error("la fecha de cobro no puede ser futura")
    if args.command == "filed" and not args.undo:
        _check_filing(parser, args, today)
    try:
        if args.command == "calc":
            return _calc(args, today)
        if args.command == "month":
            return _month(args, today)
        if args.command == "paid":
            return _paid(args, today)
        if args.command == "cancel":
            return _cancel(args, today)
        if args.command == "filed":
            return _filed(args, today)
        if args.command == "status":
            return _status(today)
        if args.command == "export":
            return _export(args)
        return _add(args)
    except (ConfigError, CfdiError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Error: {_os_problem(error)}", file=sys.stderr)
        return 1


def _os_problem(error: OSError) -> str:
    reasons = {
        FileNotFoundError: "no existe el archivo o la carpeta",
        PermissionError: "no tienes permiso",
        IsADirectoryError: "es una carpeta, no un archivo",
        NotADirectoryError: "parte de la ruta no es una carpeta",
    }
    reason = reasons.get(type(error), "no se pudo leer o escribir")
    return f"{reason}: {error.filename}" if error.filename else reason


def _amount(text: str) -> Decimal:
    if not AMOUNT_PATTERN.fullmatch(text):
        raise argparse.ArgumentTypeError(
            f"monto no válido: {text!r} (sin comas, máximo dos decimales)"
        )
    return Decimal(text)


def _positive_amount(text: str) -> Decimal:
    amount = _amount(text)
    if amount == 0:
        raise argparse.ArgumentTypeError("el monto debe ser mayor que cero")
    return amount


def _check_filing(
    parser: argparse.ArgumentParser, args: argparse.Namespace, today: date
) -> None:
    month_over = date(*next_month(args.month), 1)
    if today < month_over:
        parser.error("ese mes todavía no termina")
    if args.date and not month_over <= args.date <= today:
        parser.error("la fecha de presentación debe ser posterior al mes y no futura")


def _date(text: str) -> date:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            pass
    raise argparse.ArgumentTypeError(f"fecha no válida: {text!r} (usa AAAA-MM-DD)")


def _year_month(text: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])", text)
    if not match:
        raise argparse.ArgumentTypeError(f"mes no válido: {text!r} (usa AAAA-MM)")
    return int(match[1]), int(match[2])


# argparse only speaks English; these cover the messages this CLI can produce.
_TRANSLATIONS = (
    (r"the following arguments are required: comando", "falta el comando (calc, add, month...)"),
    (r"the following arguments are required: (.*)", r"falta indicar: \1"),
    (r"unrecognized arguments: (.*)", r"no se reconoce: \1"),
    (r"argument comando: invalid choice: (\S+).*", r"no existe el comando \1"),
    (r"argument (.*): expected .*argument.*", r"\1 necesita un valor"),
    (r"argument (.*): not allowed with argument (.*)", r"\1 no se puede usar junto con \2"),
    (r"argument (.*?): (.*)", r"\1: \2"),
)


class _HelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, "uso: " if prefix is None else prefix)


class _Parser(argparse.ArgumentParser):
    """ArgumentParser with every visible string in Spanish."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("formatter_class", _HelpFormatter)
        super().__init__(*args, add_help=False, **kwargs)
        # argparse has no public way to rename its two default groups.
        self._positionals.title = "argumentos"
        self._optionals.title = "opciones"
        self.add_argument("-h", "--help", action="help", help="muestra esta ayuda")

    def error(self, message):
        for pattern, replacement in _TRANSLATIONS:
            translated, found = re.subn(f"^{pattern}$", replacement, message)
            if found:
                message = translated
                break
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: {message}\nUsa {self.prog} --help para ver las opciones.\n")


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="ajolote",
        description=(
            "Control local de cobros e impuestos estimados para freelancers mexicanos en "
            "RESICO. No timbra facturas."
        ),
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="comando")

    calc = commands.add_parser("calc", help="calcula impuestos antes de facturar")
    calc.add_argument("subtotal", type=_positive_amount, help="subtotal sin IVA")
    calc.add_argument(
        "--accumulated",
        "-a",
        type=_amount,
        metavar="MONTO",
        help="ingreso ya acumulado en el mes (por defecto se lee del registro)",
    )
    calc.add_argument("--client", "-c", metavar="NOMBRE", help="cliente de tu configuración")

    month = commands.add_parser("month", help="resumen de lo cobrado en un mes")
    month.add_argument(
        "month", nargs="?", type=_year_month, metavar="AAAA-MM", help="por defecto, el actual"
    )

    paid = commands.add_parser("paid", help="marca una factura como cobrada")
    paid.add_argument("uuid", help="UUID de la factura")
    paid_options = paid.add_mutually_exclusive_group()
    paid_options.add_argument(
        "--date", type=_date, metavar="AAAA-MM-DD", help="por defecto, hoy"
    )
    paid_options.add_argument("--undo", action="store_true", help="quita la marca")

    cancel = commands.add_parser("cancel", help="marca un comprobante como cancelado")
    cancel.add_argument("uuid", help="UUID del comprobante")
    cancel.add_argument("--undo", action="store_true", help="quita la marca")

    commands.add_parser("status", help="declaraciones presentadas y fechas límite estimadas")

    filed = commands.add_parser("filed", help="marca un mes como declarado")
    filed.add_argument("month", type=_year_month, metavar="AAAA-MM")
    filed_options = filed.add_mutually_exclusive_group()
    filed_options.add_argument(
        "--date", type=_date, metavar="AAAA-MM-DD", help="por defecto, hoy"
    )
    filed_options.add_argument("--undo", action="store_true", help="quita la marca")

    export = commands.add_parser("export", help="genera los CSV de un mes para tu contador")
    export.add_argument("month", type=_year_month, metavar="AAAA-MM")
    export.add_argument(
        "--output", type=Path, metavar="CARPETA", help="por defecto, ajolote-AAAA-MM"
    )

    add = commands.add_parser("add", help="registra XML de facturas y complementos de pago")
    add.add_argument("files", nargs="+", type=Path, metavar="factura.xml")
    return parser


def _xdg(variable: str, fallback: str) -> Path:
    value = os.environ.get(variable, "")
    # The XDG spec says relative values must be ignored.
    return Path(value) if os.path.isabs(value) else Path.home() / fallback


def _load_config() -> Config:
    override = os.environ.get("AJOLOTE_CONFIG")
    path = Path(override) if override else _xdg("XDG_CONFIG_HOME", ".config") / "ajolote/config.toml"
    return load_config(path)


def _registry(config: Config) -> Registry:
    override = os.environ.get("AJOLOTE_DATA_DIR")
    path = Path(override) if override else _xdg("XDG_DATA_HOME", ".local/share") / "ajolote"
    return Registry(path, config.issuer_rfc)


def _calc(args: argparse.Namespace, today: date) -> int:
    accumulated = args.accumulated
    client = None
    if args.client is not None or accumulated is None:
        config = _load_config()
        if args.client is not None:
            client = config.clients.get(args.client)
            if client is None:
                known = ", ".join(sorted(config.clients)) or "ninguno"
                raise ConfigError(f"Cliente desconocido: {args.client}. Disponibles: {known}.")
        if accumulated is None:
            # Refunds can leave the month below zero; the estimate starts from zero.
            registry = _registry(config)
            collected = registry.month_income(today.year, today.month)
            _warn_issuer(registry)
            accumulated = max(collected, Decimal("0.00"))

    result = calculate(
        args.subtotal,
        accumulated,
        client.isr_retention_rate if client else Decimal("0"),
        client.iva_retention_rate if client else Decimal("0"),
    )
    _print_calculation(result, client.name if client else None)
    return 0


def _paid(args: argparse.Namespace, today: date) -> int:
    registry = _registry(_load_config())
    if args.undo:
        registry.unmark_paid(args.uuid)
        print(f"Marca de cobro retirada: {args.uuid.upper()}.")
    else:
        paid_on = args.date or today
        invoice = registry.mark_paid(args.uuid, paid_on)
        print(f"Cobro registrado: {invoice.uuid} el {paid_on.isoformat()}.")
    _warn_csv(registry)
    return 0


def _warn_issuer(registry: Registry) -> None:
    warning = registry.issuer_warning()
    if warning:
        print(f"Aviso: {warning}", file=sys.stderr)


def _warn_csv(registry: Registry) -> None:
    error = registry.csv_error
    if error is None:
        return
    reason = _os_problem(error) if isinstance(error, OSError) else error
    print(
        f"Aviso: el cambio se guardó, pero no se pudo actualizar {registry.csv_path} "
        f"({reason}). No repitas la operación; corrige el problema y el CSV se regenera "
        "en el siguiente add, paid o cancel.",
        file=sys.stderr,
    )


def _month(args: argparse.Namespace, today: date) -> int:
    year, month = args.month or (today.year, today.month)
    ledger = _registry(_load_config()).ledger()
    entries = ledger.in_month(year, month)
    _print_month(f"{year}-{month:02d}", month_summary(entries), ledger, entries)
    return 0


def _export(args: argparse.Namespace) -> int:
    year, month = args.month
    period = f"{year}-{month:02d}"
    registry = _registry(_load_config())
    ledger = registry.ledger()
    target = args.output or Path(f"ajolote-{period}")
    if target.exists() or target.is_symlink():
        raise ValueError(f"{target} ya existe. Bórrala o elige otra carpeta con --output.")
    # Build everything before touching the disk, then publish the folder in one step.
    tables = build_package(period, ledger.in_month(year, month), ledger)
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".ajolote-", dir=target.parent))
    try:
        for name, rows in tables.items():
            # The byte order mark makes Excel show accents correctly.
            write_atomic(staging / name, to_csv(rows, "utf-8-sig"))
        staging.rename(target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    _warn_issuer(registry)
    print(f"Paquete de {period} para tu contador en {target}")
    print("Contiene datos fiscales: compártelo por un medio seguro.")
    return 0


def _cancel(args: argparse.Namespace, today: date) -> int:
    registry = _registry(_load_config())
    uuid = args.uuid.upper()
    if args.undo:
        registry.undo_cancel(uuid)
        print(f"Cancelación retirada: {uuid}.")
    else:
        registry.cancel(uuid, today)
        print(f"Marcado como cancelado: {uuid}. No cuenta en ningún cálculo.")
    _warn_csv(registry)
    return 0


def _filed(args: argparse.Namespace, today: date) -> int:
    registry = _registry(_load_config())
    label = f"{args.month[0]}-{args.month[1]:02d}"
    if args.undo:
        registry.undo_filed(args.month)
        print(f"{label} ya no está marcado como presentado.")
    else:
        filed_on = args.date or today
        registry.mark_filed(args.month, filed_on)
        print(f"Declaración de {label} presentada el {filed_on.isoformat()}.")
    return 0


def _status(today: date) -> int:
    config = _load_config()
    registry = _registry(config)
    try:
        _warn_issuer(registry)
    except (CfdiError, OSError) as error:
        # The notice is optional here: deadlines do not depend on the stored XML.
        reason = _os_problem(error) if isinstance(error, OSError) else error
        print(f"Aviso: {reason}", file=sys.stderr)
    first = config.first_month
    if first is None:
        cancelled = registry.cancellations()
        dates = [
            item.date
            for item in registry.invoices()
            if item.kind == INCOME and item.uuid not in cancelled
        ]
        if not dates:
            print("No hay facturas. Agrega una o define declarations.first_month.")
            return 0
        first = (min(dates).year, min(dates).month)

    print("Declaraciones mensuales (fechas límite estimadas)")
    for status in statuses(
        first, today, registry.filings(), config.issuer_rfc, config.extra_non_business_days
    ):
        year, month = status.period
        print(f"  {year}-{month:02d}  vence {status.due.isoformat()}  {_state(status, today)}")
    print(
        "\nFechas estimadas según el sexto dígito de tu RFC. Confírmalas en el portal del SAT."
    )
    return 0


def _state(status: Status, today: date) -> str:
    if status.filed:
        late = " (después de la fecha estimada)" if status.filed > status.due else ""
        return f"presentada el {status.filed.isoformat()}{late}"
    if status.days_left < 0:
        return f"SIN PRESENTAR, vencida hace {-status.days_left} días"
    left = "vence hoy" if status.days_left == 0 else f"faltan {status.days_left} días"
    current = status.period == (today.year, today.month)
    return f"mes en curso, {left}" if current else f"pendiente, {left}"


def _money(amount: Decimal) -> str:
    return f"-${-amount:,.2f}" if amount < 0 else f"${amount:,.2f}"


def _row(label: str, amount: Decimal) -> None:
    print(f"  {label:<28}{_money(amount):>18}")


def _clean(text: str) -> str:
    # Text from an XML must not reach the terminal as control sequences.
    return "".join(c for c in text if c.isprintable())


def _print_month(label: str, summary: MonthSummary, ledger: Ledger, entries: list) -> None:
    print(f"Resumen de {label} (por fecha de cobro)")
    _row("Ingreso cobrado", summary.income)
    _row("IVA cobrado", summary.iva)
    print(f"  {'Tasa ISR RESICO':<28}{f'{summary.rate * 100:.1f}%':>18}")
    _row("ISR que genera", summary.isr)
    _row("Retención de ISR", summary.isr_retained)
    _row("Retención de IVA", summary.iva_retained)
    print()
    _row("ISR estimado a pagar", summary.isr_to_pay)
    _row("IVA estimado a pagar", summary.iva_to_pay)
    if summary.isr_surplus:
        _row("ISR retenido de más", summary.isr_surplus)
    if summary.iva_surplus:
        _row("IVA retenido de más", summary.iva_surplus)

    if summary.income < 0:
        print(
            "\nAviso: las notas de crédito superan lo cobrado; "
            "el excedente no pasa a otro mes."
        )

    print("\nCobros y devoluciones del mes (ingreso en MXN):")
    for e in entries:
        print(f"  {e.date.isoformat()}  {_money(e.income):>16}  {e.source:<15}  {_clean(e.invoice.receiver_name)}")
        print(f"              {e.invoice.uuid}")
    if not entries:
        print("  Ninguna.")

    print("\nPPD pendientes de cobro a la fecha (saldo en la moneda de la factura):")
    for item in ledger.pending:
        invoice = item.invoice
        print(
            f"  {invoice.date.date().isoformat()}  {_money(item.balance):>16}  "
            f"{_clean(invoice.currency)}  {_clean(invoice.receiver_name)}"
        )
        print(f"              {invoice.uuid}")
    if not ledger.pending:
        print("  Ninguna.")

    if ledger.warnings:
        print("\nAvisos:")
        for warning in ledger.warnings:
            print(f"  - {warning}")
    print(f"\n{NOTICE}")


def _print_calculation(result: Calculation, client_name: str | None) -> None:
    print(f"Cliente: {client_name}" if client_name else "Sin cliente: no se aplican retenciones.")
    _row("Subtotal", result.subtotal)
    _row("IVA (16 %)", result.iva)
    if client_name:
        _row("Retención de ISR", -result.isr_retained)
        _row("Retención de IVA", -result.iva_retained)
    _row("Total a cobrar", result.total_to_charge)
    print()
    _row("Acumulado previo del mes", result.accumulated)
    _row("Ingreso del mes", result.month_income)
    print(f"  {'Tasa ISR RESICO':<28}{f'{result.rate * 100:.1f}%':>18}")
    _row("ISR que genera", result.isr)
    print()
    _row("ISR por apartar", result.isr_to_pay)
    _row("IVA por apartar", result.iva_to_pay)
    _row("Total por apartar", result.set_aside)
    _row("Neto para ti", result.net)
    if result.isr_surplus:
        _row("ISR retenido de más", result.isr_surplus)
    print(f"\n{NOTICE}")


def _note(invoice: Invoice) -> str:
    if invoice.kind == PAYMENT:
        return " [complemento de pago: registra cobros]"
    if invoice.kind == CREDIT_NOTE:
        return " [nota de crédito: resta de lo cobrado]"
    if invoice.kind != INCOME:
        return f" [{KINDS[invoice.kind]}: no suma como ingreso]"
    if invoice.payment_method == DEFERRED:
        return " [PPD: no suma hasta que se cobre]"
    return ""


def _add(args: argparse.Namespace) -> int:
    registry = _registry(_load_config())
    failed = False
    for path in args.files:
        try:
            with path.open("rb") as handle:
                # One byte over the limit is enough for the parser to reject it.
                data = handle.read(MAX_BYTES + 1)
            result = registry.add(data)
        except (CfdiError, OSError) as error:
            reason = _os_problem(error) if isinstance(error, OSError) else error
            print(f"Error en {path}: {reason}", file=sys.stderr)
            failed = True
            continue
        invoice = result.invoice
        status = "Registrada" if result.added else "Duplicada (se ignora)"
        if result.repaired:
            status = "Reparada (la copia guardada estaba dañada)"
        note = _note(invoice)
        if result.cancelled:
            note += " [marcado como cancelado]"
        print(f"{status}: {path} ({invoice.uuid}){note}")
    _warn_csv(registry)
    if registry.csv_error is None:
        print(f"Registro: {registry.csv_path}")
    return 1 if failed else 0
