# Fechas límite

La fecha límite **estimada** se calcula así:

1. Día 17 del mes siguiente; si es inhábil, el siguiente día hábil.
2. Más días hábiles según el sexto dígito numérico de tu RFC (art. 5.1 del Decreto del 26 de diciembre de 2013):

| Sexto dígito | Días hábiles adicionales |
|---|---|
| 1 o 2 | 1 |
| 3 o 4 | 2 |
| 5 o 6 | 3 |
| 7 u 8 | 4 |
| 9 o 0 | 5 |

3. Inhábiles: sábados, domingos, los del art. 12 del CFF y los que agregues en `extra_non_business_days`. Las vacaciones generales del SAT **sí cuentan como hábiles** para declarar y pagar.

La herramienta no aplica la regla del art. 12 que recorre un pago cuando el último día es viernes, así que la fecha mostrada puede ser anterior a la legal. El decreto tiene excepciones y puede cambiar: confirma tu fecha en el portal del SAT.
