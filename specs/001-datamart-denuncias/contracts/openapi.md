# Contratos de API

## POST `/upload`

Entrada: archivo multipart/form-data llamado `file`.

Salida: `nombre_archivo`, `filas_recibidas`, `filas_validas` y `vista_previa`.

## POST `/validate`

Entrada: identificación del lote generado por `/upload`.

Salida válida:
- `valido: true`
- `filas_validas`
- `vista_previa` de diez filas como máximo
- mensaje de éxito

Salida inválida:
- `valido: false`
- lista `errores` con `fila` y `problema`

## POST `/etl`

Entrada: `lote_id`.

Salida: dimensiones nuevas, filas insertadas y filas reutilizadas.

Ante fallo transaccional no debe confirmar inserts parciales.

## GET `/kpis`

Salida:
- `total_denuncias`
- `por_sector`
- `por_tipo_delito`
- `por_mes`
- `por_hora`

Ante inaccesibilidad o fallo de base, la respuesta debe indicar error.

## GET `/dashboard`

Salida: datos preparados para cinco gráficos. Ante una falla conserva el estado de error
y no entrega datos de muestra ni valores fijos.
