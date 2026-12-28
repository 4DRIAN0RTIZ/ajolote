# ajolote calc

Calcula impuestos antes de facturar. No registra nada.

```bash
ajolote calc [--accumulated MONTO] [--client NOMBRE] subtotal
```

| Argumento | Significado |
|---|---|
| `subtotal` | subtotal sin IVA |
| `--client`, `-c` | cliente de tu configuración; aplica sus retenciones |
| `--accumulated`, `-a` | ingreso ya acumulado en el mes (por defecto se lee del registro) |

Los montos se escriben sin comas y con máximo dos decimales. Si omites `--accumulated`, se suma lo **cobrado** en el mes en curso; el cálculo supone que la factura nueva se cobrará ese mismo mes.

## Sin retenciones

```console
$ ajolote calc 10000
Sin cliente: no se aplican retenciones.
  Subtotal                            $10,000.00
  IVA (16 %)                           $1,600.00
  Total a cobrar                      $11,600.00

  Acumulado previo del mes                 $0.00
  Ingreso del mes                     $10,000.00
  Tasa ISR RESICO                           1.0%
  ISR que genera                         $100.00

  ISR por apartar                        $100.00
  IVA por apartar                      $1,600.00
  Total por apartar                    $1,700.00
  Neto para ti                         $9,900.00

Estimación sin IVA acreditable; no sustituye a tu contador.
```

## Con las retenciones de un cliente

```console
$ ajolote calc 10000 --client empresa
Cliente: EMPRESA FICTICIA, SA DE CV
  Subtotal                            $10,000.00
  IVA (16 %)                           $1,600.00
  Retención de ISR                      -$125.00
  Retención de IVA                    -$1,066.67
  Total a cobrar                      $10,408.33

  Acumulado previo del mes                 $0.00
  Ingreso del mes                     $10,000.00
  Tasa ISR RESICO                           1.0%
  ISR que genera                         $100.00

  ISR por apartar                          $0.00
  IVA por apartar                        $533.33
  Total por apartar                      $533.33
  Neto para ti                         $9,875.00
  ISR retenido de más                     $25.00

Estimación sin IVA acreditable; no sustituye a tu contador.
```

## Con un acumulado del mes

Al pasar de $25,000 en el mes, la tasa sube y se aplica a todo el ingreso.

```console
$ ajolote calc 5000 --accumulated 22000
Sin cliente: no se aplican retenciones.
  Subtotal                             $5,000.00
  IVA (16 %)                             $800.00
  Total a cobrar                       $5,800.00

  Acumulado previo del mes            $22,000.00
  Ingreso del mes                     $27,000.00
  Tasa ISR RESICO                           1.1%
  ISR que genera                          $77.00

  ISR por apartar                         $77.00
  IVA por apartar                        $800.00
  Total por apartar                      $877.00
  Neto para ti                         $4,923.00

Estimación sin IVA acreditable; no sustituye a tu contador.
```

Más detalle en [cómo se calcula](../calculo.md).
