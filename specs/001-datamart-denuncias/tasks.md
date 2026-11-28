# Tareas: migración al modelo mensual 2025

Las tareas T001–T023 registran la implementación anterior de denuncias individuales;
esta lista nueva cubre el cambio solicitado al grano mensual y reemplaza ese contrato.

- [X] T024 Crear `datamart_sjl_2025`, actualizar solo `DB_NAME` local y definir staging y
  modelo mensual en `backend/sql/`. Verificar `SELECT DATABASE()` y las cinco tablas.
- [X] T025 Actualizar `validacion.py` y `staging.py` para las seis columnas obligatorias,
  año 2025, enteros, UBIGEO no vacío, duplicados por fila y cero persistencia ante errores.
  Verificar errores acumulados con su línea CSV.
- [X] T026 Rehacer `etl.py` para configurar el UBIGEO desde `config.py`, contar filas
  filtradas y hacer upsert transaccional por clave mensual compuesta. Verificar inserción,
  repetición y actualización desde otro lote.
- [X] T027 Rehacer `kpis.py` y respuestas API para total, doce meses, porcentaje por
  modalidad, modalidad principal y mes máximo. Verificar datos incompletos y ausencia de
  valores de respaldo.
- [X] T028 Actualizar `frontend/index.html`, `proceso.js` y `dashboard.js` para el CSV
  mensual, el flujo visual, los recuentos ETL y tres gráficos. Verificar el flujo en
  navegador y que las tarjetas/gráficos no se soliciten antes del ETL.
- [X] T029 Actualizar especificación, contrato, modelo, plan y quickstart; ejecutar la
  suite completa y verificar que `datamart2` permanece intacta y que la nueva base solo
  contiene datos del nuevo modelo.

## Dependencias

T024 → T025 → T026 → T027 → T028 → T029.
