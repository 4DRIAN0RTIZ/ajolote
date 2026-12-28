"""User configuration (issuer data and client catalog)."""

import re
import tomllib
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from ajolote.tax import IVA_RATE

RFC_PATTERN = re.compile(r"[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Client:
    name: str
    isr_retention_rate: Decimal
    iva_retention_rate: Decimal


@dataclass(frozen=True)
class Config:
    issuer_rfc: str
    issuer_name: str
    clients: dict[str, Client]
    first_month: tuple[int, int] | None = None
    extra_non_business_days: frozenset[date] = frozenset()


def load_config(path: Path) -> Config:
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle, parse_float=Decimal)
    except FileNotFoundError:
        raise ConfigError(
            f"No existe la configuración {path}. Copia config.example.toml ahí y edítalo."
        ) from None
    except tomllib.TOMLDecodeError as error:
        line = re.search(r"at line (\d+)", str(error))
        where = f" cerca de la línea {line[1]}" if line else " al final"
        raise ConfigError(
            f"Hay un error de escritura en {path}{where}. Revisa comillas, corchetes y "
            "signos = comparando con config.example.toml."
        ) from None
    except UnicodeDecodeError:
        raise ConfigError(f"Guarda {path} como texto UTF-8.") from None
    except OSError:
        raise ConfigError(f"No se pudo abrir {path}. Revisa sus permisos.") from None

    issuer = data.get("issuer")
    if not isinstance(issuer, dict):
        raise ConfigError("Falta la sección [issuer].")
    rfc = str(issuer.get("rfc", "")).strip().upper()
    if not RFC_PATTERN.fullmatch(rfc):
        raise ConfigError("issuer.rfc falta o no tiene formato de RFC.")

    entries = data.get("clients", {})
    if not isinstance(entries, dict):
        raise ConfigError("[clients] debe ser una tabla.")
    clients = {key: _client(key, value) for key, value in entries.items()}
    declarations = data.get("declarations", {})
    if not isinstance(declarations, dict):
        raise ConfigError("[declarations] debe ser una tabla.")
    return Config(
        rfc,
        str(issuer.get("name", "")),
        clients,
        _month(declarations.get("first_month")),
        _days(declarations.get("extra_non_business_days", [])),
    )


def _month(value: object) -> tuple[int, int] | None:
    if value is None:
        return None
    match = re.fullmatch(r"([1-9]\d{3})-(0[1-9]|1[0-2])", str(value))
    if not match:
        raise ConfigError('declarations.first_month debe ser "AAAA-MM".')
    return int(match[1]), int(match[2])


def _days(value: object) -> frozenset[date]:
    error = ConfigError("declarations.extra_non_business_days debe ser una lista de fechas.")
    if not isinstance(value, list):
        raise error
    days = set()
    for item in value:
        if isinstance(item, str):
            try:
                item = date.fromisoformat(item)
            except ValueError:
                raise error from None
        if not isinstance(item, date) or isinstance(item, datetime):
            raise error
        days.add(item)
    return frozenset(days)


def _client(key: str, value: object) -> Client:
    if not isinstance(value, dict):
        raise ConfigError(f"clients.{key} debe ser una tabla.")
    return Client(
        name=str(value.get("name", key)),
        isr_retention_rate=_rate(key, value, "isr_retention_rate", Decimal("1")),
        iva_retention_rate=_rate(key, value, "iva_retention_rate", IVA_RATE),
    )


def _rate(key: str, entry: dict, field: str, maximum: Decimal) -> Decimal:
    value = entry.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise ConfigError(f"clients.{key}.{field} es obligatorio y debe ser un número.")
    rate = Decimal(value)
    if not rate.is_finite() or not 0 <= rate <= maximum:
        raise ConfigError(
            f"clients.{key}.{field} debe estar entre 0 y {maximum} (fracción, no porcentaje)."
        )
    return rate
