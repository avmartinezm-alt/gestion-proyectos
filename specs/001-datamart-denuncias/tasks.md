# Tareas: Datamart Denuncias SJL

Las tareas T001–T023 registran la implementación anterior de denuncias individuales;
esta lista nueva cubre el cambio solicitado al grano mensual y reemplaza ese contrato.

- [X] T024 Crear `datamart_sjl_2025`, actualizar solo `DB_NAME` local y definir staging y
  modelo mensual en `backend/sql/`. Verificar `SELECT DATABASE()` y las cinco tablas.
- [X] T025 Actualizar `validacion.py` y `staging.py` para las seis columnas obligatorias,
  rango anual dinámico, enteros, UBIGEO no vacío, duplicados mensuales y cero persistencia
  ante errores. Verificar errores acumulados con su línea CSV.
- [X] T026 Rehacer `etl.py` para configurar el UBIGEO desde `config.py`, contar filas
  filtradas y hacer upsert transaccional por clave mensual compuesta como defensa
  incremental. Verificar inserción, repetición, años distintos y actualización desde otro
  lote.
- [X] T027 Rehacer `kpis.py` y respuestas API para totales generales/anuales, tendencia
  multi-año, porcentaje por modalidad y máximos seleccionados/generales. Verificar datos
  ausentes y ausencia de valores de respaldo.
- [X] T028 Actualizar `frontend/index.html`, `dashboard.js` y estilos para el CSV mensual,
  el selector de año, rango dinámico, flujo visual, recuentos ETL y gráficos. Verificar que
  los indicadores no se soliciten antes del ETL.
- [X] T029 Actualizar especificación, contrato, modelo, plan y quickstart; ejecutar la
  suite completa y verificar que `datamart2` permanece intacta y que la nueva base solo
  contiene datos del nuevo modelo.
- [X] T030 Ampliar la validación para años entre 2000 y el año actual y duplicados por
  año, mes, UBIGEO y modalidad; rechazar lotes completos antes de guardar staging.
- [X] T031 Integrar años distintos sin reemplazar datos existentes y verificar que cada
  combinación año-mes obtiene su propia fila y clave de tiempo.
- [X] T032 Exponer totales generales y por año, tendencia multi-año y KPIs de modalidad y
  mes para el filtro seleccionado y para el total general.
- [X] T033 Añadir selector anual, rango de años derivado de la base y tendencia resaltada;
  mantener el dashboard condicionado al éxito del ETL y actualizar la documentación.
- [X] T034 Filtrar en Staging por `UBIGEO_OBJETIVO` antes de validar, mostrar filas
  descartadas y retenidas, conservar números de línea originales y probar el CSV 2026:
  70 filas de SJL, 24 322 denuncias y cero duplicados dentro del UBIGEO.

## Dependencias

T024 → T025 → T026 → T027 → T028 → T029.
