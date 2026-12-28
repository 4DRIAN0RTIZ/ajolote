# ajolote export

Genera los CSV de un mes para tu contador.

```bash
ajolote export [--output CARPETA] AAAA-MM
```

```console
$ ajolote export 2026-11 --output "$AJOLOTE_DATA_DIR/paquete"
Paquete de 2026-11 para tu contador en /tmp/ajolote-demo/paquete
Contiene datos fiscales: compártelo por un medio seguro.
```

Crea la carpeta `ajolote-AAAA-MM` (o la de `--output`) con `resumen.csv`, `facturas.csv`, `cobros.csv`, `retenciones.csv` y `pendientes.csv`. No sobrescribe una carpeta existente. Los textos que podrían ejecutarse como fórmula en una hoja de cálculo se guardan con `'` al inicio.

Los archivos contienen datos fiscales: compártelos por un medio seguro.
