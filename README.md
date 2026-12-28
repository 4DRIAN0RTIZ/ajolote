![ajolote: cobros e impuestos RESICO, en tu terminal](assets/banner.webp)

# ajolote

**Descubre cuánto es tuyo antes de gastarlo.**

Control local de cobros e impuestos estimados para freelancers mexicanos en
RESICO. Lee los XML de tus facturas y te dice cuánto cobrar, cuánto apartar y
qué meses te faltan por declarar. Tus datos no salen de tu máquina.

## Instalación

Requiere Python 3.11 o superior. Desde la carpeta del repositorio:

```bash
uv tool install .    # o bien: pipx install .
mkdir -p ~/.config/ajolote
cp -i config.example.toml ~/.config/ajolote/config.toml
```

Pon en `config.toml` tu RFC y las tasas de retención de cada cliente.

## Uso

```bash
ajolote calc 10000 --client empresa   # cuánto cobrar y apartar
ajolote add factura.xml pago.xml      # registra CFDI 4.0 y complementos
ajolote paid <UUID>                   # marca un cobro (--date, --undo)
ajolote cancel <UUID>                 # marca una cancelación (--undo)
ajolote month 2026-06                 # resumen del mes
ajolote status                        # declaraciones y fechas límite
ajolote filed 2026-06                 # marca un mes como declarado
ajolote export 2026-06                # CSV para tu contador
```

Cada comando admite `--help`. Puedes cambiar las rutas de configuración y datos
con `AJOLOTE_CONFIG` y `AJOLOTE_DATA_DIR`. Los datos no se cifran: respáldalos y
protégelos como cualquier documento fiscal.

Más detalle: [cómo se calcula](website/content/latest/calculo.md) y el resto de
la documentación en [`website/content/latest/`](website/content/latest/).

## Desarrollo

```bash
uv run --no-project --with pytest python -m pytest
```

Las ramas de trabajo salen de `dev`; `main` publica releases. Los commits siguen
Conventional Commits. No subas facturas, RFCs ni montos reales al repositorio.

## Licencia

MIT. Ver [LICENSE](LICENSE).

---

> **Aviso:** ajolote **no sustituye a un contador**. Sus cifras son estimaciones:
> solo conoce los cobros que registras y no considera IVA acreditable. No timbra
> ni declara. Verifica tasas, límites y fechas contra la ley vigente y el portal
> del SAT.
