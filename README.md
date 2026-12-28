![ajolote: cobros e impuestos RESICO, en tu terminal](assets/banner.webp)

# ajolote

Control local de cobros e impuestos estimados para freelancers mexicanos en
RESICO.

**Sabe cuánto es tuyo antes de gastarlo.**

Calcula cuánto cobrar y cuánto apartar, y lleva un registro de tus facturas
emitidas a partir de sus XML.

¿Primera vez? Sigue [Primeros 10 minutos](PRIMEROS_PASOS.md). Para tu contador:
[lista de revisión](REVISION_CONTADOR.md).

No timbra facturas, no se conecta al SAT ni a ningún PAC y no guarda
contraseñas, e.firma ni certificados.

## Aviso importante

- No sustituye a un contador.
- RESICO grava el ingreso **efectivamente cobrado**. La herramienta solo sabe lo
  que le dicen tus XML y tus marcas de cobro: si no registras un cobro o un
  complemento, el resumen quedará mal. Una factura PUE se da por cobrada en su
  fecha; si la cobraste otro día, márcala.
- Verifica las reglas, tasas y límites contra la ley vigente (art. 113-E a
  113-J de la LISR y la LIVA).

## Instalación

Requiere Python 3.11 o superior. Desde la carpeta del repositorio:

```bash
uv tool install .
# o bien
pipx install .
```

## Configuración

```bash
mkdir -p ~/.config/ajolote
cp -i config.example.toml ~/.config/ajolote/config.toml
```

Pon tu RFC y tus clientes. Las tasas de retención se definen por cliente y van
como fracción (`0.0125` = 1.25 %). Ambas son obligatorias; usa `0` si el cliente
no retiene.

| Qué            | Ubicación                                                     | Variable para cambiarla |
|----------------|---------------------------------------------------------------|-------------------------|
| Configuración  | `$XDG_CONFIG_HOME/ajolote/config.toml` (`~/.config/ajolote/`) | `AJOLOTE_CONFIG`        |
| Datos          | `$XDG_DATA_HOME/ajolote/` (`~/.local/share/ajolote/`)         | `AJOLOTE_DATA_DIR`      |

## Uso

```bash
ajolote calc 10000                     # sin retenciones
ajolote calc 10000 --client empresa    # con las retenciones del cliente
ajolote calc 5000 --accumulated 22000  # indicando el acumulado del mes
ajolote add factura1.xml pago1.xml     # facturas y complementos de pago (CFDI 4.0)
ajolote paid <UUID>                    # marca como cobrada hoy
ajolote paid <UUID> --date 2026-07-02  # o en otra fecha
ajolote paid <UUID> --undo             # quita la marca
ajolote month                          # resumen del mes en curso
ajolote month 2026-06                  # resumen de otro mes
ajolote cancel <UUID>                  # marca un comprobante como cancelado
ajolote cancel <UUID> --undo
ajolote status                         # qué meses faltan de declarar
ajolote filed 2026-06 --date 2026-07-20
ajolote filed 2026-06 --undo
ajolote export 2026-06                 # CSV del mes para tu contador
```

Los montos se escriben sin comas y con máximo dos decimales. Si omites
`--accumulated`, se suma lo **cobrado** en el mes en curso; el cálculo supone que
la factura nueva se cobrará ese mismo mes.

### Fecha de cobro

El mes en que suma cada factura se decide así, en este orden:

1. **Complementos de pago** (CFDI tipo P, Pagos 2.0): usan `FechaPago` y el
   importe pagado. Con pagos parciales, el ingreso, el IVA y las retenciones se
   prorratean. Si hay alguno, se ignora la marca manual y la fecha PUE; lo que
   el complemento no cubra sigue pendiente.
2. **Marca manual** (`ajolote paid`): toda la factura en la fecha indicada.
3. **Fecha de la factura**, si no es PPD.

Una factura PPD sin complemento ni marca queda pendiente y no suma.

Las marcas se guardan en `cobros.json`, en la carpeta de datos, aparte de los
XML. Respáldalo: no se puede reconstruir. Volver a ejecutar `paid` cambia la
fecha y `ajolote paid <UUID> --undo` quita la marca.

Si la misma parcialidad aparece en dos complementos (por ejemplo, uno sustituido),
se cuenta solo el emitido más recientemente y se muestra un aviso.

### Cancelaciones

El XML no dice si un comprobante se canceló: márcalo con `ajolote cancel`. Sirve
para facturas, complementos y notas de crédito. Lo cancelado no cuenta en ningún
cálculo (en el CSV aparece con `Cancelada = sí`). La marca se guarda en
`cancelaciones.json`.

Si registras una factura que sustituye a otra (relación 04) y la original no está
marcada como cancelada, `month` muestra un aviso. Lo mismo ocurre con una nota de
crédito que sustituye a otra: mientras no canceles la original, se restan las dos.

### Notas de crédito

Las facturas de egreso se ligan con su factura por `CfdiRelacionados`:

1. Primero reducen lo que aún no se ha cobrado de la factura relacionada.
2. El resto se considera dinero devuelto: resta ingreso, IVA y retenciones (los
   de la nota) en el mes de la **fecha de la nota**.
3. No pueden devolver más de lo cobrado; el sobrante se ignora con aviso.
4. Sin factura relacionada, se resta completa en su fecha, con aviso. Una nota
   sustituta (relación 04) sin factura propia usa la de la nota que sustituye.
5. Si la factura relacionada no está registrada o usa otra moneda, no se aplica,
   con aviso.

Si el mes queda negativo, no se estiman impuestos por debajo de cero ni se pasa
el excedente a otro mes; consúltalo con tu contador.

### Declaraciones y fechas límite

`ajolote status` lista cada mes desde `declarations.first_month` (o tu factura
más antigua) hasta el actual: presentado, pendiente con días restantes o vencido.
`ajolote filed` solo guarda tu marca en `declaraciones.json`; no consulta al SAT.

La fecha límite **estimada** se calcula así:

1. Día 17 del mes siguiente; si es inhábil, el siguiente día hábil.
2. Más días hábiles según el sexto dígito numérico de tu RFC: 1-2 un día, 3-4
   dos, 5-6 tres, 7-8 cuatro, 9-0 cinco (art. 5.1 del Decreto del 26 de diciembre
   de 2013).
3. Inhábiles: sábados, domingos, los del art. 12 del CFF y los que agregues en
   `extra_non_business_days`. Las vacaciones generales del SAT **sí cuentan como
   hábiles** para declarar y pagar.

La herramienta no aplica la regla del art. 12 que recorre un pago cuando el
último día es viernes, así que la fecha mostrada puede ser anterior a la legal.
El decreto tiene excepciones y puede cambiar; confirma tu fecha en el portal del
SAT.

### Paquete para el contador

`ajolote export AAAA-MM` crea la carpeta `ajolote-AAAA-MM` (o la de `--output`)
con `resumen.csv`, `facturas.csv`, `cobros.csv`, `retenciones.csv` y
`pendientes.csv`. No sobrescribe una carpeta existente. Los textos que podrían
ejecutarse como fórmula en una hoja de cálculo se guardan con `'` al inicio.

### Resumen mensual

`ajolote month` muestra ingreso e IVA cobrados, tasa e ISR generado, retenciones
de ISR e IVA **tomadas de los XML** (no de tu configuración), ISR e IVA estimados
a pagar, retenciones en exceso, las facturas que se contaron y las PPD pendientes
a la fecha. No considera IVA acreditable.

### Cómo se calcula

- IVA: 16 % sobre el subtotal. No contempla tasa 0, exentos ni región fronteriza.
- ISR: la tasa del tramo se aplica a **todo** el ingreso del mes, no de forma
  marginal. Si una factura nueva te sube de tramo, el cálculo incluye la
  diferencia sobre lo ya acumulado.

| Ingreso mensual hasta | Tasa  |
|-----------------------|-------|
| $25,000.00            | 1.0 % |
| $50,000.00            | 1.1 % |
| $83,333.33            | 1.5 % |
| $208,333.33           | 2.0 % |
| $3,500,000.00         | 2.5 % |

- Las retenciones del cliente reducen lo que cobras y lo que apartas. Si el ISR
  retenido supera al generado, el excedente se muestra aparte y no compensa IVA.
- El IVA acreditable de tus gastos no se considera.
- El límite anual de RESICO ($3,500,000) no se vigila todavía.
- `calc` no resta del total por apartar las retenciones en exceso de otras
  facturas del mes; el total del mes está en `ajolote month`.

### Registro de facturas

Cada XML se copia a `xml/<UUID>.xml` dentro de la carpeta de datos. Esos archivos
y tus marcas (`cobros.json`, `cancelaciones.json`,
`declaraciones.json`) son la fuente de verdad; `facturas.csv` se regenera en cada
`add`, `paid` y `cancel`, así que no lo edites a mano.

- Los UUID repetidos se ignoran. Si la copia guardada se dañó, volver a agregar
  el XML original la repara.
- Si `facturas.csv` no se puede regenerar (por ejemplo, está bloqueado), el
  cambio se guarda de todas formas y se muestra un aviso.
- Se rechazan comprobantes cuyo RFC emisor no sea el tuyo. Si cambias
  `issuer.rfc`, los ya guardados con otro RFC se ignoran y se muestra un aviso.
- Las facturas de ingreso suman y las notas de crédito restan. Nómina y traslado
  se guardan sin efecto. Las de pago solo registran cobros.
- En moneda extranjera, los cobros por complemento usan el tipo de cambio del
  pago; los PUE y las marcas manuales usan el `TipoCambio` de la factura, que
  puede no ser el del día de cobro.

Los datos no se cifran. Respáldalos y protégelos como cualquier documento fiscal.

## Desarrollo

```bash
uv run --no-project --with pytest python -m pytest
```

Las ramas de trabajo salen de `dev`; `main` publica releases. Los commits siguen
Conventional Commits y el changelog se genera con git-cliff. No subas facturas,
RFCs ni montos reales al repositorio.

## Licencia

MIT. Ver [LICENSE](LICENSE).
