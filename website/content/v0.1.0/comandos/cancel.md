# ajolote cancel

El XML no dice si un comprobante se canceló: tienes que marcarlo tú. Sirve para facturas, complementos y notas de crédito. No cancela nada ante el SAT.

```bash
ajolote cancel [--undo] uuid
```

```console
$ ajolote cancel aaaaaaaa-0000-4000-8000-000000000001
Marcado como cancelado: AAAAAAAA-0000-4000-8000-000000000001. No cuenta en ningún cálculo.
```

```console
$ ajolote cancel aaaaaaaa-0000-4000-8000-000000000001 --undo
Cancelación retirada: AAAAAAAA-0000-4000-8000-000000000001.
```

Lo cancelado no cuenta en ningún cálculo (en el CSV aparece con `Cancelada = sí`). La marca se guarda en `cancelaciones.json`.

Si registras una factura que sustituye a otra (relación 04) y la original no está marcada como cancelada, `month` muestra un aviso. Lo mismo ocurre con una nota de crédito que sustituye a otra: mientras no canceles la original, se restan las dos.
