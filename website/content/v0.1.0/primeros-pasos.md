# Primeros 10 minutos

Esta guía usa los ejemplos del repositorio: `git clone https://github.com/4DRIAN0RTIZ/ajolote.git && cd ajolote`.

Vas a probar la herramienta con facturas inventadas, sin tocar tus datos. Los archivos de `examples/` no tienen validez fiscal.

## Instalar

Sigue la [instalación](instalacion.md) y quédate en la carpeta del proyecto.

## Preparar un espacio de prueba

Estas dos líneas hacen que ajolote use la configuración de ejemplo y una carpeta temporal. Solo duran mientras esté abierta esa terminal (bash o zsh).

```bash
export AJOLOTE_CONFIG="$PWD/config.example.toml"
export AJOLOTE_DATA_DIR="$(mktemp -d)"
```

## ¿Cuánto cobrar en la siguiente factura?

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

Fíjate en **Total a cobrar**, **Total por apartar** y **Neto para ti**.

## Registrar las facturas de ejemplo

```bash
ajolote add examples/*.xml
```

Son cuatro: una factura pagada de una vez (PUE), una a pagar después (PPD), el complemento que registra el pago de la mitad y una nota de crédito que devuelve parte de la primera.

## Ver el mes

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

## Marcar un cobro

Si una factura PUE la cobraste otro día, o te pagaron una PPD y aún no emites el complemento, márcala con su UUID (aparece en `ajolote month`):

```bash
ajolote paid aaaaaaaa-0000-4000-8000-000000000001 --date 2026-11-04
ajolote paid aaaaaaaa-0000-4000-8000-000000000001 --undo
```

La factura PPD del ejemplo ya tiene complemento, así que no admite marca: registra el complemento.

También puedes calcular la siguiente factura y revisar tus declaraciones:

```bash
ajolote calc 5000
ajolote status
ajolote filed 2026-11
```

## Preparar el paquete para tu contador

```bash
ajolote export 2026-11 --output "$AJOLOTE_DATA_DIR/paquete"
```

## Pasar a tus datos reales

```bash
unset AJOLOTE_CONFIG AJOLOTE_DATA_DIR
mkdir -p ~/.config/ajolote
test -f ~/.config/ajolote/config.toml || curl -fsSL -o ~/.config/ajolote/config.toml \
  https://raw.githubusercontent.com/4DRIAN0RTIZ/ajolote/main/config.example.toml
```

Edita ese archivo con tu RFC y tus clientes, y registra tus XML con `ajolote add`. Antes de confiar en las cifras, revísalas con tu contador.
