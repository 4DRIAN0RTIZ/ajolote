![ajolote: cobros e impuestos RESICO, en tu terminal](https://raw.githubusercontent.com/4DRIAN0RTIZ/ajolote/main/assets/banner.webp)

# ajolote

**Descubre cuánto es tuyo antes de gastarlo.**

Control local de cobros e impuestos estimados para freelancers mexicanos en
RESICO, desde la terminal y sin que tus datos salgan de tu máquina.

**Documentación:** <https://ajolote.cuevaneander.tech>

## Instalación

Requiere Python 3.11 o superior.

```bash
uv tool install ajolote    # o bien: pipx install ajolote
mkdir -p ~/.config/ajolote
test -f ~/.config/ajolote/config.toml || curl -fsSL -o ~/.config/ajolote/config.toml \
  https://raw.githubusercontent.com/4DRIAN0RTIZ/ajolote/main/config.example.toml
ajolote --help
```

## Desarrollo

```bash
uv run --no-project --with pytest python -m pytest
```

## Licencia

MIT. Ver [LICENSE](https://github.com/4DRIAN0RTIZ/ajolote/blob/main/LICENSE).

---

> **Aviso:** ajolote **no sustituye a un contador**. Sus cifras son estimaciones;
> verifícalas contra la ley vigente y el portal del SAT.
