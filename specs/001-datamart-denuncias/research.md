# Investigación técnica

## Carga y validación de CSV

- **Decisión**: Leer el archivo con pandas y conservar el número de fila de datos.
- **Rationale**: pandas facilita detectar columnas y tipos.
- **Alternativa considerada**: módulo CSV estándar, descartado por duplicar validaciones.

## Persistencia de staging

- **Decisión**: Crear `staging_denuncias` con el SHA-256 del archivo como `lote_id`,
  `fila_csv`, estado y datos normalizados.
- **Rationale**: Permite auditar cargas y evita procesar lotes inválidos.
- **Alternativa considerada**: staging únicamente en memoria, descartado por perder trazabilidad.

## Modelo analítico

- **Decisión**: Mantener las tablas existentes y adaptar nombres exactos tras inspeccionar DDL.
- **Rationale**: Reutiliza el esquema ya creado.
- **Alternativa considerada**: recrear las tablas, descartada por indicar que ya existen.

## Idempotencia

- **Decisión**: Usar el SHA-256 de los bytes del archivo como `lote_id`, `fila_csv` como
  segunda parte de la identidad y una clave única en staging. Como `fact_denuncia` no guarda
  esa identidad, mantener la relación en `etl_denuncia_origen` con clave primaria
  `(lote_id, fila_csv)` y FK a `fact_denuncia.id_denuncia`. Reutilizar dimensiones por clave
  natural.
- **Rationale**: Permite reejecutar o volver a subir el mismo archivo sin duplicar hechos,
  manteniendo intactas las tablas existentes.
- **Alternativa considerada**: añadir clave de lote a `fact_denuncia` o borrar y recargar
  hechos; se descartan para no alterar el modelo existente ni eliminar datos.

## Configuración

- **Decisión**: Leer `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` y `DB_NAME` desde `.env`;
  el valor local de `DB_NAME` será `datamart2`.
- **Rationale**: Cumple la constitución.

## Datos faltantes

- **Decisión**: Mostrar error explícito. No usar ceros, promedios ni datos ficticios como respaldo.
- **Rationale**: Cumple la regla constitucional y evita resultados engañosos.
