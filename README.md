![ajolote: cobros e impuestos RESICO, en tu terminal](assets/banner.webp)

# ajolote

**Descubre cuánto es tuyo antes de gastarlo.**

Control local de cobros e impuestos estimados para freelancers mexicanos en
RESICO, desde la terminal y sin que tus datos salgan de tu máquina.

**Documentación:** <https://ajolote.cuevaneander.tech>

## Instalación

Requiere Python 3.11 o superior. Desde la carpeta del repositorio:

```bash
uv tool install .    # o bien: pipx install .
mkdir -p ~/.config/ajolote
cp -i config.example.toml ~/.config/ajolote/config.toml
ajolote --help
```

## Desarrollo

```bash
uv run --no-project --with pytest python -m pytest
```

## Licencia

MIT. Ver [LICENSE](LICENSE).

---

> **Aviso:** ajolote **no sustituye a un contador**. Sus cifras son estimaciones;
> verifícalas contra la ley vigente y el portal del SAT.
