# ajolote status

Lista qué declaraciones mensuales has presentado y las fechas límite estimadas.

```bash
ajolote status
```

Salida con las facturas de ejemplo el 28 de diciembre de 2026 (los días cambian según la fecha en que lo ejecutes):

```console
$ ajolote status
Declaraciones mensuales (fechas límite estimadas)
  2026-11  vence 2026-12-24  SIN PRESENTAR, vencida hace 4 días
  2026-12  vence 2027-01-25  mes en curso, faltan 28 días

Fechas estimadas según el sexto dígito de tu RFC. Confírmalas en el portal del SAT.
```

Revisa cada mes desde `declarations.first_month` (o el de tu factura más antigua) hasta el actual. Cómo se obtienen las fechas: [fechas límite](../fechas.md).
