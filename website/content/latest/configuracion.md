# Configuración

Desde la carpeta del repositorio:

```bash
mkdir -p ~/.config/ajolote
test -f ~/.config/ajolote/config.toml || curl -fsSL -o ~/.config/ajolote/config.toml \
  https://raw.githubusercontent.com/4DRIAN0RTIZ/ajolote/main/config.example.toml
```

Edita ese archivo con tu RFC y tus clientes.

## El archivo config.toml

```toml
# Copia este archivo a ~/.config/ajolote/config.toml y pon tus datos.
# Las tasas van como fracción: 0.0125 = 1.25 %.

[issuer]
rfc = "XOJI740919U48"          # RFC de prueba del SAT: cámbialo por el tuyo
name = "PERSONA DE PRUEBA"

# Cliente persona moral que te retiene. Confirma las tasas con tu contador.
[clients.empresa]
name = "EMPRESA FICTICIA, SA DE CV"
isr_retention_rate = 0.0125
iva_retention_rate = 0.106667

# Cliente sin retenciones.
[clients.particular]
name = "CLIENTE PARTICULAR"
isr_retention_rate = 0
iva_retention_rate = 0

# Opcional: para `ajolote status`.
[declarations]
# Primer mes a revisar. Si se omite, el de tu factura más antigua.
# first_month = "2026-01"
# Días inhábiles adicionales que recorren la fecha límite (p. ej. Jueves y
# Viernes Santos). NO pongas las vacaciones generales del SAT: para declarar y
# pagar cuentan como días hábiles (art. 12 del CFF).
extra_non_business_days = []
```

- `[issuer]`: tu RFC y tu nombre. Se rechazan comprobantes cuyo RFC emisor no sea el tuyo. Si cambias `issuer.rfc`, los ya guardados con otro RFC se ignoran y se muestra un aviso.
- `[clients.<nombre>]`: un bloque por cliente. El `<nombre>` es el que usas en `ajolote calc --client`.
- Las tasas van como fracción (`0.0125` = 1.25 %). Ambas son obligatorias; usa `0` si el cliente no retiene. Confirma las tasas con tu contador.
- `[declarations]` es opcional. `first_month` es el primer mes que revisa [`status`](comandos/status.md); `extra_non_business_days` agrega días inhábiles a las [fechas límite](fechas.md).

## Dónde se guarda todo

| Qué | Ubicación | Variable para cambiarla |
|---|---|---|
| Configuración | `$XDG_CONFIG_HOME/ajolote/config.toml` (`~/.config/ajolote/`) | `AJOLOTE_CONFIG` |
| Datos | `$XDG_DATA_HOME/ajolote/` (`~/.local/share/ajolote/`) | `AJOLOTE_DATA_DIR` |

## Tus datos

Cada XML se copia a `xml/<UUID>.xml` dentro de la carpeta de datos. Esos archivos y tus marcas (`cobros.json`, `cancelaciones.json`, `declaraciones.json`) son la fuente de verdad. `facturas.csv` se regenera en cada `add`, `paid` y `cancel`, así que no lo edites a mano.

Las marcas no se pueden reconstruir a partir de los XML: respáldalas. Los datos **no se cifran**; protégelos como cualquier documento fiscal.
