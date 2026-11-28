# Contrato de API mensual

## POST `/upload`

Entrada multipart/form-data con el archivo CSV `file`.

Salida: `lote_id`, `nombre_archivo`, `filas_recibidas`.

## POST `/validate`

Entrada JSON: `{"lote_id": "<sha256>"}`.

Salida válida: `valido`, `filas_validas`, mensaje y vista previa (hasta diez filas con
columnas obligatorias solamente).

Salida inválida: `valido: false` y `errores`, cada uno con `fila` y `problema`. No se
guarda ninguna fila en staging.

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
dentro de una transacción.

## GET `/kpis` y GET `/dashboard`

Ambos consultan únicamente el modelo persistido y devuelven:

- `anio`, `total_denuncias`;
- `por_mes`: doce elementos con `mes`, `nombre_mes` y `total`;
- `por_modalidad`: `modalidad`, `total` y `porcentaje`;
- `modalidad_principal`: modalidad, total y porcentaje;
- `mes_mas_denuncias`: mes, nombre y total.

Si faltan meses, no hay cantidades positivas o falla la consulta, se responde con un error
explícito; no se devuelven series prefijadas.
