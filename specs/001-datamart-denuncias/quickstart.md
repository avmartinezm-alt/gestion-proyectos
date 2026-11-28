# Guía rápida de validación

1. Crear un entorno virtual con Python 3.
2. Crear `backend/.env` a partir de `backend/.env.example`.
3. Completar credenciales MySQL sin escribirlas en el código.
4. Confirmar que existe la base `datamart2`.
5. Confirmar el DDL real con `SHOW CREATE TABLE` antes de implementar el ETL.
6. Instalar las dependencias propuestas.

## Validaciones esperadas

- Archivo válido: éxito y vista previa de máximo diez filas; pulsar **Integrar lote validado** para ejecutar el ETL y actualizar los indicadores.
- Sin columna obligatoria: rechazo con nombre de columna faltante.
- FECHA incorrecta: rechazo con fila y explicación.
- HORA negativa, mayor que 23 o no entera: rechazo con fila y explicación.
- SECTOR o TIPO_DELITO vacío: rechazo con fila y explicación.
- Archivo vacío: rechazo comprensible.
- Archivo inválido: no se integra en staging y no habilita el botón de ETL.

## Validación del ETL

1. Ejecutar `/etl` una vez y registrar el total integrado.
2. Ejecutar `/etl` con el mismo lote.
3. Confirmar que el total no crece y que no aparecen dimensiones duplicadas.

## Validación del dashboard

1. Abrir el dashboard con datos integrados.
2. Confirmar cinco gráficos y el aviso de datos ficticios.
3. Simular o provocar un fallo de consulta y confirmar que se muestra un error, no valores de respaldo.
