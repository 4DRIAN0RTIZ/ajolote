# ajolote filed

Guarda que ya declaraste un mes. Solo guarda tu marca: **no presenta la declaración** ni consulta al SAT.

```bash
ajolote filed [--date AAAA-MM-DD | --undo] AAAA-MM
```

Ejemplo ejecutado el 28 de diciembre de 2026:

```console
$ ajolote filed 2026-11
Declaración de 2026-11 presentada el 2026-12-28.
```

```console
$ ajolote filed 2026-11 --undo
2026-11 ya no está marcado como presentado.
```

Sin `--date`, se usa la fecha de hoy. La marca se guarda en `declaraciones.json`.
