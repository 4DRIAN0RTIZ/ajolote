import csv
from datetime import date
from decimal import Decimal as D

import pytest

from fixtures import ISSUER_RFC, UUID_1, UUID_2, cfdi, complement, pago
from ajolote.cfdi import CfdiError
from ajolote.registry import Registry


@pytest.fixture
def registry(tmp_path):
    return Registry(tmp_path / "data", ISSUER_RFC)


def rows(registry):
    with registry.csv_path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_add_stores_original_xml_and_derives_csv(registry):
    assert registry.add(cfdi()).added is True
    assert (registry.data_dir / "xml" / f"{UUID_1}.xml").read_bytes() == cfdi()
    [row] = rows(registry)
    assert row["Nombre_Receptor"] == "CLIENTE FICTICIO, SA DE CV"
    assert row["Ingreso_MXN"] == "1000.00"


def test_duplicate_uuid_is_ignored_case_insensitively(registry):
    registry.add(cfdi(uuid=UUID_1.replace("1", "a")))
    result = registry.add(cfdi(uuid=UUID_1.replace("1", "A")))
    assert result.added is False
    assert len(rows(registry)) == 1


def test_foreign_issuer_is_rejected_and_not_stored(registry):
    with pytest.raises(CfdiError):
        registry.add(cfdi(issuer="MISC491214B86"))
    assert registry.invoices() == []


def test_month_income_sums_only_income_of_that_month(registry):
    registry.add(cfdi())
    registry.add(cfdi(uuid=UUID_2, kind="N"))
    registry.add(cfdi(uuid=UUID_2.replace("2", "3"), date="2026-07-01T00:00:00"))
    assert registry.month_income(2026, 6) == D("1000.00")


def test_csv_is_rebuilt_from_xml(registry):
    registry.add(cfdi())
    registry.csv_path.write_text("garbage", encoding="utf-8")
    registry.add(cfdi(uuid=UUID_2))
    assert [row["UUID"] for row in rows(registry)] == [UUID_1, UUID_2]


def test_csv_neutralizes_spreadsheet_formulas(registry):
    registry.add(cfdi(receiver_name="=1+1"))
    assert rows(registry)[0]["Nombre_Receptor"] == "'=1+1"


def test_manual_mark_survives_csv_regeneration(registry):
    registry.add(cfdi(method="PPD"))
    assert rows(registry)[0]["Fecha_Cobro"] == ""
    registry.mark_paid(UUID_1.lower(), date(2026, 7, 2))
    registry.csv_path.unlink()
    registry.add(cfdi(uuid=UUID_2))
    first = next(row for row in rows(registry) if row["UUID"] == UUID_1)
    assert (first["Fecha_Cobro"], first["Cobrado_MXN"]) == ("2026-07-02", "1000.00")
    assert registry.month_income(2026, 7) == D("1000.00")
    assert (registry.data_dir / "xml" / f"{UUID_1}.xml").read_bytes() == cfdi(method="PPD")


def test_mark_requires_a_registered_income_invoice(registry):
    registry.add(cfdi(kind="E"))
    for uuid in (UUID_1, UUID_2):
        with pytest.raises(CfdiError):
            registry.mark_paid(uuid, date(2026, 7, 2))


def test_mark_is_refused_when_a_complement_exists(registry):
    registry.add(cfdi(method="PPD"))
    registry.add(complement(UUID_2, pago()))
    with pytest.raises(CfdiError, match="complemento"):
        registry.mark_paid(UUID_1, date(2026, 7, 2))


def test_damaged_marks_file_is_never_overwritten(registry):
    registry.add(cfdi(method="PPD"))
    registry.marks_path.write_text("{broken", encoding="utf-8")
    with pytest.raises(CfdiError):
        registry.mark_paid(UUID_1, date(2026, 7, 2))
    assert registry.marks_path.read_text(encoding="utf-8") == "{broken"


def test_cancellation_is_user_data_and_can_be_undone(registry):
    registry.add(cfdi())
    registry.cancel(UUID_1.lower(), date(2026, 6, 20))
    registry.add(cfdi(uuid=UUID_2))  # regenerates the CSV
    first = next(row for row in rows(registry) if row["UUID"] == UUID_1)
    assert (first["Cancelada"], first["Cobrado_MXN"]) == ("sí", "")
    assert registry.month_income(2026, 6) == D("1000.00")
    registry.undo_cancel(UUID_1)
    assert registry.month_income(2026, 6) == D("2000.00")


def test_cancel_requires_a_registered_document(registry):
    with pytest.raises(CfdiError):
        registry.cancel(UUID_1, date(2026, 6, 20))
    registry.add(cfdi())
    with pytest.raises(CfdiError):
        registry.undo_cancel(UUID_1)


def test_cancelled_invoice_cannot_be_marked_paid(registry):
    registry.add(cfdi(method="PPD"))
    registry.cancel(UUID_1, date(2026, 6, 20))
    with pytest.raises(CfdiError, match="cancelada"):
        registry.mark_paid(UUID_1, date(2026, 6, 20))


def test_filings_can_be_recorded_and_undone(registry):
    registry.mark_filed((2026, 5), date(2026, 6, 10))
    assert registry.filings() == {(2026, 5): date(2026, 6, 10)}
    registry.undo_filed((2026, 5))
    assert registry.filings() == {}
    with pytest.raises(CfdiError):
        registry.undo_filed((2026, 5))


def test_damaged_cancellations_file_is_never_overwritten(registry):
    registry.add(cfdi())
    registry.cancellations_path.write_text("[1]", encoding="utf-8")
    with pytest.raises(CfdiError):
        registry.cancel(UUID_1, date(2026, 6, 20))
    assert registry.cancellations_path.read_text(encoding="utf-8") == "[1]"
