# ajolote paid

Marca una factura como cobrada, en la fecha que indiques.

```bash
ajolote paid [--date AAAA-MM-DD | --undo] uuid
```

```console
$ ajolote paid aaaaaaaa-0000-4000-8000-000000000001 --date 2026-11-04
Cobro registrado: AAAAAAAA-0000-4000-8000-000000000001 el 2026-11-04.
```

```console
$ ajolote paid aaaaaaaa-0000-4000-8000-000000000001 --undo
Marca de cobro retirada: AAAAAAAA-0000-4000-8000-000000000001.
```

- Sin `--date`, se usa la fecha de hoy. La fecha no puede ser futura.
- Volver a ejecutar `paid` cambia la fecha; `--undo` quita la marca.
- Si la factura ya tiene un complemento de pago, el complemento manda y no se admite la marca.
- Las marcas se guardan en `cobros.json`. Respáldalo: no se puede reconstruir.

La regla completa está en [fecha de cobro](../calculo.md).
