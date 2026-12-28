# ajolote add

Registra XML de facturas y complementos de pago (CFDI 4.0, Pagos 2.0).

```bash
ajolote add factura.xml [factura.xml ...]
```

```console
$ ajolote add examples/*.xml
Registrada: examples/1-factura-pue.xml (AAAAAAAA-0000-4000-8000-000000000001)
Registrada: examples/2-factura-ppd.xml (AAAAAAAA-0000-4000-8000-000000000002) [PPD: no suma hasta que se cobre]
Registrada: examples/3-complemento-de-pago.xml (AAAAAAAA-0000-4000-8000-000000000003) [complemento de pago: registra cobros]
Registrada: examples/4-nota-de-credito.xml (AAAAAAAA-0000-4000-8000-000000000004) [nota de crédito: resta de lo cobrado]
Registro: /tmp/ajolote-demo/facturas.csv
```

- Los UUID repetidos se ignoran. Si la copia guardada se dañó, volver a agregar el XML original la repara.
- Se rechazan comprobantes cuyo RFC emisor no sea el tuyo.
- Las facturas de ingreso suman y las notas de crédito restan. Nómina y traslado se guardan sin efecto. Las de pago solo registran cobros.
- Si `facturas.csv` no se puede regenerar (por ejemplo, está bloqueado), el cambio se guarda de todas formas y se muestra un aviso.

En [cómo se calcula](../calculo.md) está el detalle de complementos y notas de crédito.
