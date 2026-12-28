# ajolote month

Resumen de lo cobrado en un mes. Sin argumento muestra el mes en curso.

```bash
ajolote month [AAAA-MM]
```

Con las cuatro facturas de ejemplo registradas:

```console
$ ajolote month 2026-11
Resumen de 2026-11 (por fecha de cobro)
  Ingreso cobrado                     $19,000.00
  IVA cobrado                          $3,040.00
  Tasa ISR RESICO                           1.0%
  ISR que genera                         $190.00
  Retención de ISR                       $237.50
  Retención de IVA                     $2,026.67

  ISR estimado a pagar                     $0.00
  IVA estimado a pagar                 $1,013.33
  ISR retenido de más                     $47.50

Cobros y devoluciones del mes (ingreso en MXN):
  2026-11-03        $10,000.00  PUE              EMPRESA FICTICIA, SA DE CV
              AAAAAAAA-0000-4000-8000-000000000001
  2026-11-20        $10,000.00  complemento      EMPRESA FICTICIA, SA DE CV
              AAAAAAAA-0000-4000-8000-000000000002
  2026-11-25        -$1,000.00  nota de crédito  EMPRESA FICTICIA, SA DE CV
              AAAAAAAA-0000-4000-8000-000000000004

PPD pendientes de cobro a la fecha (saldo en la moneda de la factura):
  2026-11-05        $10,408.33  MXN  EMPRESA FICTICIA, SA DE CV
              AAAAAAAA-0000-4000-8000-000000000002

Estimación sin IVA acreditable; no sustituye a tu contador.
```

Muestra ingreso e IVA cobrados, tasa e ISR generado, retenciones de ISR e IVA **tomadas de los XML** (no de tu configuración), ISR e IVA estimados a pagar, retenciones en exceso, las facturas que se contaron y las PPD pendientes a la fecha. No considera IVA acreditable.
