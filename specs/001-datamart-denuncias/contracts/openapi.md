# Contrato de API mensual

## POST `/upload`

Entrada multipart/form-data con el archivo CSV `file`.

Salida: `lote_id`, `nombre_archivo`, `filas_recibidas`.

## POST `/validate`

Entrada JSON: `{"lote_id": "<sha256>"}`.

El endpoint filtra primero por el UBIGEO configurado y valida solo las filas retenidas.
Tanto si la validación es válida como si falla, la respuesta incluye
`ubigeo_objetivo`, `filas_descartadas_filtro` y `filas_filtradas`.

Salida válida: `valido`, `filas_validas`, mensaje y vista previa (hasta diez filas con
columnas obligatorias solamente).

Salida inválida: `valido: false` y `errores`, cada uno con la línea original `fila` y
`problema`. No se guarda ninguna fila en staging.

## POST `/etl`

Entrada JSON: `{"lote_id": "<sha256>"}`.

Salida:

```json
{
  "mensaje": "La integración ETL terminó correctamente.",
  "filas_insertadas": 0,
  "filas_actualizadas": 0,
  "filas_descartadas_filtro": 0
}
```

La integración aplica upsert por clave compuesta y confirma staging, dimensiones y hechos
dentro de una transacción. Las cargas nuevas no reemplazan ni borran años ya integrados.

## GET `/kpis` y GET `/dashboard`

Parámetro opcional: `anio` (entero). Si se omite, el filtro considera todos los años.
Ambos endpoints consultan únicamente el modelo persistido y devuelven:

- `anios_disponibles` y `rango_anios` calculados desde la base;
- `anio_seleccionado`, `total_denuncias` según el filtro y `total_general`;
- `total_por_anio` con un total por cada año;
- `por_mes`: todos los meses cargados, en orden por año y mes, con `anio`, `mes`,
  `nombre_mes` y `total`;
- `por_modalidad` y `por_modalidad_general`, cada uno con `modalidad`, `total` y
  `porcentaje`;
- `modalidad_principal` según el filtro y `modalidad_principal_general`;
- `mes_mas_denuncias` según el filtro y `mes_mas_denuncias_general`, ambos identificados
  por año y mes;
- `anio_mas_denuncias`.

Si no hay datos, el año solicitado no está cargado o falla la consulta, se responde con
un error explícito; no se devuelven series prefijadas ni valores de respaldo.
