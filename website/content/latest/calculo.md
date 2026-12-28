# Cómo se calcula

## Fecha de cobro

El mes en que suma cada factura se decide así, en este orden:

1. **Complementos de pago** (CFDI tipo P, Pagos 2.0): usan `FechaPago` y el importe pagado. Con pagos parciales, el ingreso, el IVA y las retenciones se prorratean. Si hay alguno, se ignora la marca manual y la fecha PUE; lo que el complemento no cubra sigue pendiente.
2. **Marca manual** (`ajolote paid`): toda la factura en la fecha indicada.
3. **Fecha de la factura**, si no es PPD.

Una factura PPD sin complemento ni marca queda pendiente y no suma. Si la misma parcialidad aparece en dos complementos (por ejemplo, uno sustituido), se cuenta solo el emitido más recientemente y se muestra un aviso.

## IVA

`calc` aplica 16 % sobre el subtotal; `month` y `export` usan el IVA de cada XML. `calc` no contempla tasa 0, exentos ni región fronteriza. El IVA acreditable de tus gastos no se considera.

## ISR

La tasa del tramo se aplica a **todo** el ingreso del mes, no de forma marginal. Si una factura nueva te sube de tramo, el cálculo incluye la diferencia sobre lo ya acumulado.

| Ingreso mensual hasta | Tasa |
|---|---|
| $25,000.00 | 1.0 % |
| $50,000.00 | 1.1 % |
| $83,333.33 | 1.5 % |
| $208,333.33 | 2.0 % |
| $3,500,000.00 | 2.5 % |

## Retenciones

Las retenciones del cliente reducen lo que cobras y lo que apartas. Si el ISR retenido supera al generado, el excedente se muestra aparte y no compensa IVA.

## Notas de crédito

Las facturas de egreso se ligan con su factura por `CfdiRelacionados`:

1. Primero reducen lo que aún no se ha cobrado de la factura relacionada.
2. El resto se considera dinero devuelto: resta ingreso, IVA y retenciones (los de la nota) en el mes de la **fecha de la nota**.
3. No pueden devolver más de lo cobrado; el sobrante se ignora con aviso.
4. Sin factura relacionada, se resta completa en su fecha, con aviso. Una nota sustituta (relación 04) sin factura propia usa la de la nota que sustituye.
5. Si la factura relacionada no está registrada o usa otra moneda, no se aplica, con aviso.

Si el mes queda negativo, no se estiman impuestos por debajo de cero ni se pasa el excedente a otro mes; consúltalo con tu contador.

## Moneda extranjera

Los cobros por complemento usan el tipo de cambio del pago; los PUE y las marcas manuales usan el `TipoCambio` de la factura, que puede no ser el del día de cobro.
