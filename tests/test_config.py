from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from fixtures import CONFIG, ISSUER_RFC
from ajolote.config import ConfigError, load_config


def write(tmp_path, text):
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_issuer_and_clients_with_decimal_rates(tmp_path):
    config = load_config(write(tmp_path, CONFIG))
    assert config.issuer_rfc == ISSUER_RFC
    assert config.clients["acme"].isr_retention_rate == D("0.0125")
    assert config.clients["acme"].iva_retention_rate == D("0.106667")


def test_shipped_example_is_valid():
    example = Path(__file__).parent.parent / "config.example.toml"
    assert load_config(example).clients


@pytest.mark.parametrize(
    "text",
    [
        "",
        '[issuer]\nrfc = "NOPE"\n',
        f'[issuer]\nrfc = "{ISSUER_RFC}"\n[clients.a]\nisr_retention_rate = 0\n',
        f'[issuer]\nrfc = "{ISSUER_RFC}"\n[clients.a]\n'
        "isr_retention_rate = 1.25\niva_retention_rate = 0\n",
        f'[issuer]\nrfc = "{ISSUER_RFC}"\n[clients.a]\n'
        "isr_retention_rate = 0\niva_retention_rate = 0.5\n",
        "not toml [",
    ],
)
def test_invalid_config_is_rejected(tmp_path, text):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, text))


def test_missing_file_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "absent.toml")


def test_loads_filing_settings(tmp_path):
    text = CONFIG + (
        '\n[declarations]\nfirst_month = "2026-03"\n'
        'extra_non_business_days = [2027-03-25, "2027-03-26"]\n'
    )
    config = load_config(write(tmp_path, text))
    assert config.first_month == (2026, 3)
    assert config.extra_non_business_days == {date(2027, 3, 25), date(2027, 3, 26)}


def test_filing_settings_are_optional(tmp_path):
    config = load_config(write(tmp_path, CONFIG))
    assert (config.first_month, config.extra_non_business_days) == (None, frozenset())


@pytest.mark.parametrize(
    "line",
    ['first_month = "2026-13"', 'first_month = 2026', 'extra_non_business_days = ["x"]',
     'extra_non_business_days = "2027-03-25"'],
)
def test_invalid_filing_settings_are_rejected(tmp_path, line):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, f"{CONFIG}\n[declarations]\n{line}\n"))
