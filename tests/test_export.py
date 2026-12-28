import csv

from fixtures import UUID_1, UUID_2, cfdi, credit_note

from test_cli import add, env, run  # noqa: F401  (env is a fixture)


def table(directory, name):
    with (directory / name).open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def test_export_writes_a_package_for_the_accountant(env, capsys):  # noqa: F811
    add(env, capsys, "a.xml", cfdi(subtotal="30000.00"))
    add(env, capsys, "b.xml", cfdi(uuid=UUID_2, method="PPD"))
    target = env / "paquete"
    code, out, _ = run(capsys, "export", "2026-06", "--output", str(target))
    assert code == 0 and str(target) in out
    assert sorted(p.name for p in target.iterdir()) == [
        "cobros.csv", "facturas.csv", "pendientes.csv", "resumen.csv", "retenciones.csv",
    ]
    assert [row["UUID"] for row in table(target, "facturas.csv")] == [UUID_1]
    assert table(target, "cobros.csv")[0]["Ingreso_MXN"] == "30000.00"
    [retention] = table(target, "retenciones.csv")
    assert (retention["Retencion_ISR"], retention["Retencion_IVA"]) == ("12.50", "106.67")
    summary = {row["Concepto"]: row["Valor"] for row in table(target, "resumen.csv")}
    assert summary["ISR estimado a pagar"] == "317.50"
    assert "IVA acreditable" in summary["Nota"]
    assert [row["UUID"] for row in table(target, "pendientes.csv")] == [UUID_2]


def test_export_neutralizes_formulas_but_keeps_negative_numbers(env, capsys, monkeypatch):  # noqa: F811
    monkeypatch.chdir(env)
    add(env, capsys, "a.xml", cfdi(receiver_name="=HYPERLINK(1)", date="2026-05-01T00:00:00"))
    add(env, capsys, "n.xml", credit_note(UUID_2, date="2026-06-10T00:00:00"))
    assert run(capsys, "export", "2026-05", "--output", "may")[0] == 0
    assert table(env / "may", "facturas.csv")[0]["Nombre_Receptor"] == "'=HYPERLINK(1)"
    assert run(capsys, "export", "2026-06", "--output", "june")[0] == 0
    assert table(env / "june", "cobros.csv")[0]["Ingreso_MXN"] == "-1000.00"


def test_export_uses_a_default_folder_and_never_overwrites(env, capsys, monkeypatch):  # noqa: F811
    monkeypatch.chdir(env)
    assert run(capsys, "export", "2026-06")[0] == 0
    assert (env / "ajolote-2026-06" / "resumen.csv").is_file()
    code, _, err = run(capsys, "export", "2026-06")
    assert code == 1 and "ya existe" in err
