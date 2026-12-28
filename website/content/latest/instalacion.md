# Instalación

Requiere Python 3.11 o superior. Se instala desde PyPI. Elige una opción.

Con [uv](https://docs.astral.sh/uv/):

```bash
uv tool install ajolote
```

Con [pipx](https://pipx.pypa.io/):

```bash
pipx install ajolote
```

Comprueba que quedó instalado:

```bash
ajolote --help
```

Si el sistema no encuentra el comando, ejecuta `uv tool update-shell` o `pipx ensurepath` y abre otra terminal.

Sigue con la [configuración](configuracion.md).

## Configuración inicial

```bash
mkdir -p ~/.config/ajolote
test -f ~/.config/ajolote/config.toml || curl -fsSL -o ~/.config/ajolote/config.toml \
  https://raw.githubusercontent.com/4DRIAN0RTIZ/ajolote/main/config.example.toml
```

Después pon tu RFC y tus clientes en ese archivo.
