# Tasks: Datamart de Denuncias SJL

**Input**: Design documents from `specs/001-datamart-denuncias/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/openapi.md`

**Organization**: Las tareas siguen la secuencia de etapas solicitada. US1 = carga y validación,
US2 = ETL, US3 = KPIs y dashboard.

## Formato

- Cada tarea tiene checkbox, identificador secuencial y rutas concretas.
- `[P]` marca tareas ejecutables en paralelo.
- Las verificaciones forman parte de la descripción para que cada tarea pueda comprobarse.

## Fase 1: Configuración

**Objetivo**: preparar dependencias, credenciales locales y acceso comprobable a MySQL.

- [X] T001 Registrar el DDL proporcionado para `dim_tiempo`, `dim_ubicacion`, `dim_tipo_delito` y `fact_denuncia` en `specs/001-datamart-denuncias/data-model.md` y ajustar `specs/001-datamart-denuncias/plan.md`. Verificar que coinciden columnas, tipos, nullabilidad, claves y relaciones con las cuatro salidas de `SHOW CREATE TABLE`.
- [X] T002 Crear `backend/requirements.txt` con las versiones fijadas en `specs/001-datamart-denuncias/plan.md`. Verificar instalación con `python -m pip install -r backend/requirements.txt` y `python -m pip show fastapi pandas SQLAlchemy PyMySQL`.
- [X] T003 Crear o actualizar `.gitignore` para excluir `backend/.env` y `backend/data/uploads/`; crear `backend/.env.example` con `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` y `DB_NAME`, sin valores sensibles. Verificar con `git check-ignore backend/.env backend/data/uploads/prueba.csv` si existe repositorio; fuera de Git, comprobar ambos patrones y que las cinco variables están vacías.
- [X] T004 Crear `backend/app/config.py` y `backend/app/database.py` para leer configuración desde `.env` y abrir conexión SQLAlchemy a `datamart2`. Verificar con una prueba de conexión que `SELECT DATABASE(), 1` devuelve `datamart2` y `1`.
- [X] T005 Crear `backend/app/main.py` y `backend/app/api/routes.py` con la aplicación FastAPI y registro de rutas. Verificar `GET /openapi.json` y confirmar que lista `/upload`, `/validate`, `/etl`, `/kpis` y `/dashboard`.

## Fase 2: Carga y validación (US1, prioridad P1)

**Objetivo**: admitir CSV, revisar todas las filas y guardar staging solo si todo el archivo es válido.

**Prueba independiente**: subir un CSV válido y recibir vista previa de hasta 10 filas; subir archivos con errores y comprobar mensajes por fila sin inserciones en staging.

- [X] T006 [US1] Crear `backend/app/services/carga.py` para leer CSV, calcular el SHA-256 de los bytes originales como `lote_id` y conservar temporalmente la carga previa a validación en `backend/data/uploads/`. Verificar que dos subidas byte a byte idénticas producen el mismo `lote_id` y que un archivo vacío o ilegible se informa como error.
- [X] T007 [US1] Implementar `POST /upload` en `backend/app/api/routes.py` y la transferencia del archivo desde `frontend/js/api.js`. Verificar una respuesta con `lote_id`, nombre y cantidad de filas al subir un CSV de prueba.
- [X] T008 [US1] Crear `backend/app/services/validacion.py` y `backend/tests/test_validacion.py` con estas reglas: FECHA en formato exacto AAAA-MM-DD; HORA entera entre 0 y 23; SECTOR y TIPO_DELITO no vacíos; cabecera con las cuatro columnas obligatorias. Verificar con `pytest backend/tests/test_validacion.py` casos válidos, una fila por regla inválida, columnas faltantes y numeración de fila.
- [X] T009 [US1] Crear `backend/sql/001_staging.sql` con la definición de `staging_denuncias` de `specs/001-datamart-denuncias/data-model.md`: `lote_id CHAR(64)`, `fila_csv INT UNSIGNED`, `fecha DATE`, `sector VARCHAR(150)`, `tipo_delito VARCHAR(150)`, `hora TINYINT UNSIGNED`, `estado` restringido a `VALIDO` o `CARGADO`, y clave única `(lote_id, fila_csv)`. Verificar ejecución del DDL y `SHOW CREATE TABLE staging_denuncias`.
- [X] T010 [US1] Crear `backend/app/services/staging.py` para insertar en una transacción únicamente archivos que pasaron todas las reglas. Verificar con `SELECT COUNT(*) FROM staging_denuncias WHERE lote_id = '<hash>'`: filas correctas para un CSV válido y cero para cualquier CSV inválido.
- [X] T011 [US1] Implementar `POST /validate` en `backend/app/api/routes.py` para devolver errores con fila/problema o éxito y vista previa de hasta 10 filas. Verificar respuestas para los dos casos con `backend/tests/test_api.py` y revisar que el JSON de error esté en español.

## Fase 3: ETL (US2, prioridad P2)

**Objetivo**: integrar staging en dimensiones y hechos sin duplicar lotes, dimensiones ni hechos.

**Prueba independiente**: procesar el mismo archivo válido dos veces y confirmar por SELECT que las cantidades analíticas no aumentan en la segunda ejecución.

- [X] T012 [US2] Crear `backend/app/services/etl.py` para mapear las columnas existentes según `specs/001-datamart-denuncias/data-model.md`, derivar año/mes/día de la semana y normalizar espacios exteriores de sector y tipo. Verificar un registro de staging contra los valores derivados y las dimensiones correspondientes mediante SELECT.
- [X] T013 [US2] Crear `backend/sql/002_etl_origen.sql` con `etl_denuncia_origen` según `specs/001-datamart-denuncias/data-model.md`: `lote_id CHAR(64)`, `fila_csv INT UNSIGNED`, `id_denuncia INT`, PK `(lote_id, fila_csv)`, ID de hecho único y FK a `fact_denuncia.id_denuncia`. Verificar DDL y `SHOW CREATE TABLE etl_denuncia_origen`.
- [X] T014 [US2] Implementar en `backend/app/services/etl.py` la inserción/reutilización de dimensiones y hechos por fila fuente, registrar el mapeo en `etl_denuncia_origen` y marcar staging como `CARGADO` en una sola transacción. Verificar que la re-ejecución mantiene iguales los recuentos y que el lote figura como `CARGADO` mediante SELECT.
- [X] T015 [US2] Crear `backend/tests/test_etl.py` con prueba de primera ejecución, repetición y rollback ante fallo. Verificar `pytest backend/tests/test_etl.py` y comparar antes/después los recuentos del modelo estrella.
- [X] T016 [US2] Implementar `POST /etl` en `backend/app/api/routes.py` para aceptar `lote_id`, ejecutar ETL y devolver filas insertadas/reutilizadas o un error explícito. Verificar la respuesta HTTP con un lote válido y que reintentar el mismo lote no cambia el total.

## Fase 4: KPIs (US3, prioridad P3)

**Objetivo**: calcular indicadores consultando exclusivamente el modelo persistido.

**Prueba independiente**: comparar el resultado de cada KPI con recuentos SQL sobre datos de prueba conocidos.

- [X] T017 [US3] Crear `backend/app/services/kpis.py` con consultas para total, sector, tipo de delito, mes y hora usando las tablas existentes. Verificar cada salida comparándola con un `SELECT ... COUNT(*)` equivalente sobre `fact_denuncia` y dimensiones.
- [X] T018 [US3] Implementar `GET /kpis` en `backend/app/api/routes.py` y respuestas de error si la consulta falla o no hay datos para presentar. Verificar el JSON con datos conocidos y confirmar el error visible/HTTP cuando la base no está disponible, sin KPI de respaldo.

## Fase 5: Dashboard (US3, prioridad P3)

**Objetivo**: mostrar la carga, los errores y los cinco gráficos alimentados desde la base de datos.

**Prueba independiente**: abrir el dashboard con datos integrados, revisar los cinco KPI y desconectar MySQL para confirmar que no se muestran datos de reemplazo.

- [X] T019 [US3] Crear `frontend/index.html` y `frontend/css/styles.css` con formulario de CSV, zona de mensajes, vista previa y aviso visible de que los datos son ficticios. Verificar en navegador que todos los textos visibles están en español y aparece el aviso.
- [X] T020 [US3] Crear `frontend/js/api.js` y `frontend/js/carga.js` para enviar CSV a `/upload` y `/validate`, presentar éxito/errores por fila y renderizar máximo 10 filas de vista previa; permitir integrar el lote validado vía `/etl`. Verificar un CSV válido e inválido en navegador y confirmar que el inválido no aparece en staging con SELECT.
- [X] T021 [US3] Crear `frontend/js/dashboard.js` con cinco gráficos Chart.js que consuman `/kpis` o `/dashboard`, sin arreglos ni valores de ejemplo como fallback. Verificar cada serie comparándola con la respuesta API y mostrar un mensaje de error cuando esta falle.
- [X] T022 [US3] Servir `frontend/` desde `backend/app/main.py` en el mismo origen y exponer `GET /dashboard` con los datos agregados. Verificar `GET /dashboard` con respuesta válida, abrir `/` desde el servidor y confirmar que una consulta fallida muestra error en vez de datos prefijados.

## Fase 6: Verificación integral

- [X] T023 Ejecutar escenarios de `specs/001-datamart-denuncias/quickstart.md` y ajustar ese documento solo si cambian los comandos o resultados. Verificar el flujo CSV válido, CSV inválido, ETL repetido, cinco KPI y error de base desconectada.

## Dependencias y orden de ejecución

- T001 desbloquea el mapeo de dimensiones del ETL (T012–T016).
- T002–T005 son configuración e infraestructura común.
- Carga/validación US1: T006 → T007; T008 y T009 pueden prepararse en paralelo una vez fijado el contrato; T010 depende de T008 y T009; T011 depende de T006–T010.
- ETL US2 depende de T001, T009 y T010; T012 → T013 → T014 → T015/T016.
- KPI US3 depende de T014; T017 → T018.
- Dashboard depende de T005 y T018; T019/T020 pueden avanzar en paralelo con T017, T021 depende de T018/T020 y T022 integra servidor/API/UI.
- T023 depende de todas las etapas incluidas en la entrega.

## Oportunidades de paralelismo

- T002 y T003 son independientes.
- T008 (reglas y tests) y T009 (DDL) pueden desarrollarse en paralelo tras acordar el contrato de staging.
- T018 (estructura visual) puede avanzar junto con T016 mientras los contratos JSON se mantienen estables.

## Estrategia incremental

1. Completar configuración e infraestructura.
2. Entregar US1 como MVP: carga, validación, vista previa y staging condicionado a validación total.
3. Añadir US2 y verificar idempotencia con el mismo archivo/lote.
4. Añadir US3: primero KPI consultables por API y luego los gráficos.
5. Ejecutar validación integral y confirmar manejo explícito de errores.
