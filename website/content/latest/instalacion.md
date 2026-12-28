# Instalación

Requiere Python 3.11 o superior. El repositorio es privado y no hay ningún paquete publicado: se instala desde el código fuente, así que necesitas acceso al repositorio.

Entra a la carpeta del proyecto y elige una opción.

Con [uv](https://docs.astral.sh/uv/):

```bash
uv tool install .
```

Con [pipx](https://pipx.pypa.io/):

```bash
pipx install .
```

Comprueba que quedó instalado:

```bash
ajolote --help
```

Si el sistema no encuentra el comando, ejecuta `uv tool update-shell` o `pipx ensurepath` y abre otra terminal.

Sigue con la [configuración](configuracion.md).
