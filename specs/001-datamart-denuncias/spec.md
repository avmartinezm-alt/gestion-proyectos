# Feature Specification: Datamart de Denuncias SJL

**Feature Branch**: `001-datamart-denuncias`

**Created**: 2026-11-28

**Status**: Draft

**Input**: Aplicación web personal llamada "Datamart Denuncias SJL" para cargar, validar,
staging, integrar y visualizar ficticiamente denuncias desde un archivo CSV.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Cargar y validar un CSV (Priority: P1)

El usuario abre la página de carga, selecciona un archivo CSV de denuncias y lo
envía. El sistema revisa todas las filas antes de guardarlas y comunica con precisión
si el archivo puede utilizarse.

**Why this priority**: Sin una carga y validación confiable no existe una fuente válida
para staging, indicadores ni visualizaciones.

**Independent Test**: Puede probarse cargando por separado archivos válidos e inválidos
y verificando el resultado de validación y la vista previa.

**Acceptance Scenarios**:

1. **Given** un archivo CSV con las columnas FECHA, SECTOR, TIPO_DELITO y HORA,
   **When** todas las filas cumplen las reglas,
   **Then** el sistema muestra éxito y una vista previa de hasta 10 filas.
2. **Given** un archivo CSV con datos inválidos,
   **When** el usuario lo carga,
   **Then** el sistema no guarda filas y muestra el número de fila y el problema
   encontrado en español.
3. **Given** un archivo que no contiene alguna columna obligatoria,
   **When** el usuario lo carga,
   **Then** el sistema rechaza el archivo e informa las columnas faltantes.

---

### User Story 2 - Integrar denuncias en el datamart (Priority: P2)

Después de una validación correcta, el usuario inicia o recibe la integración de las
filas validadas. El sistema guarda primero las filas en staging y luego organiza la
información en categorías de tiempo, ubicación y tipo de delito junto con una fila por
denuncia.

**Why this priority**: Permite convertir los datos cargados en información analítica
consultable y evitar la pérdida de la separación entre carga cruda y modelo analítico.

**Independent Test**: Puede probarse cargando el mismo archivo válido varias veces y
confirmando que no aparecen denuncias duplicadas ni categorías redundantes.

**Acceptance Scenarios**:

1. **Given** filas validadas,
   **When** se acepta su integración,
   **Then** las filas quedan disponibles para staging y en el modelo analítico sin
   duplicar denuncias.
2. **Given** una denuncia con una fecha o categoría ya existente,
   **When** se integra nuevamente,
   **Then** se reutiliza la dimensión correspondiente y no se crea una categoría
   duplicada.
3. **Given** que el mismo archivo se procesa más de una vez,
   **When** se ejecuta una nueva integración,
   **Then** el resultado final no aumenta por duplicación.

---

### User Story 3 - Consultar KPIs y gráficos (Priority: P3)

El usuario abre el dashboard y consulta los indicadores calculados a partir de los
datos integrados: total de denuncias, distribución por sector, distribución por tipo
de delito, distribución por mes y distribución por hora.

**Why this priority**: Proporciona el valor visual final del datamart y permite revisar
los patrones de las denuncias ficticias.

**Independent Test**: Puede probarse con datos conocidos y comparando cada gráfico y
total con los recuentos esperados.

**Acceptance Scenarios**:

1. **Given** denuncias integradas,
   **When** el usuario abre el dashboard,
   **Then** se muestran un gráfico para cada KPI solicitado.
2. **Given** que no existe información disponible,
   **When** el dashboard solicita un KPI,
   **Then** muestra un error visible y no sustituyó el dato por un valor ficticio.
3. **Given** datos existentes,
   **When** el usuario recarga el dashboard,
   **Then** los gráficos reflejan únicamente los datos persistidos y no datos
   incluidos directamente en la página.

---

### Edge Cases

- Un CSV vacío debe rechazarse con un mensaje comprensible.
- Una fila puede tener FECHA mal escrita o con un formato distinto de AAAA-MM-DD.
- Una fila puede tener HORA fuera del rango 0 a 23 o con contenido no numérico.
- SECTOR o TIPO_DELITO puede estar vacío, contener solo espacios o no tener contenido.
- Faltan una o varias columnas obligatorias o existen columnas adicionales.
- La integración se ejecuta repetidamente con el mismo conjunto de denuncias.
- El proceso falla antes o durante el almacenamiento, sin permitir datos parciales
  visibles como si fueran válidos.
- No existen registros suficientes para calcular uno o más KPIs.
- El número de fila mostrado debe corresponder al CSV cargado y ser fácil de localizar.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema MUST permitir que el usuario seleccione y cargue un archivo CSV
  desde una página web.
- **FR-002**: El sistema MUST identificar como obligatorias las columnas FECHA, SECTOR,
  TIPO_DELITO y HORA.
- **FR-003**: El sistema MUST rechazar el archivo si falta al menos una columna obligatoria
  y debe nombrar las columnas faltantes.
- **FR-004**: El sistema MUST validar que FECHA tenga el formato AAAA-MM-DD.
- **FR-005**: El sistema MUST validar que HORA sea un número entero entre 0 y 23.
- **FR-006**: El sistema MUST rechazar filas cuyo SECTOR o TIPO_DELITO esté vacío o contenga
  solo espacios.
- **FR-007**: Para cada fila inválida, el sistema MUST indicar el número de fila y el
  problema específico en español.
- **FR-008**: El sistema MUST bloquear el guardado cuando existe al menos una fila inválida.
- **FR-009**: Cuando todas las filas son válidas, el sistema MUST mostrar un mensaje de
  éxito y una vista previa de hasta 10 filas.
- **FR-010**: El sistema MUST almacenar las filas validadas en una etapa temporal antes
  de integrarlas al modelo analítico.
- **FR-011**: El sistema MUST separar conceptualmente las etapas de carga, validación,
  staging, integración, cálculo de indicadores y dashboard.
- **FR-012**: El sistema MUST integrar las denuncias en categorías de tiempo, ubicación
  y tipo de delito, con una fila analítica por denuncia.
- **FR-013**: La integración MUST ser repetible sin duplicar denuncias ni dimensiones.
- **FR-014**: El sistema MUST calcular el total de denuncias.
- **FR-015**: El sistema MUST calcular las denuncias agrupadas por sector.
- **FR-016**: El sistema MUST calcular las denuncias agrupadas por tipo de delito.
- **FR-017**: El sistema MUST calcular las denuncias agrupadas por mes.
- **FR-018**: El sistema MUST calcular las denuncias agrupadas por hora.
- **FR-019**: El dashboard MUST presentar un gráfico distinto para cada indicador.
- **FR-020**: El dashboard MUST obtener todos sus datos desde la información persistida
  y mostrar un error explícito cuando no pueda consultar o recuperar un dato.
- **FR-021**: La interfaz MUST indicar de forma visible que los datos son ficticios.
- **FR-022**: Los mensajes visibles y comentarios de interfaz MUST estar en español.

### Key Entities *(include if feature involves data)*

- **Denuncia validada**: Representa una fila aceptada del CSV; contiene fecha, sector,
  tipo de delito y hora.
- **Etapa temporal**: Contiene temporalmente las denuncias validadas hasta su integración.
- **Dimensión de tiempo**: Agrupa atributos de fecha como año, mes y día de la semana.
- **Dimensión de ubicación**: Representa los sectores de las denuncias.
- **Dimensión de tipo de delito**: Representa las categorías de tipos de delito.
- **Hecho de denuncia**: Una fila analítica por denuncia, relacionada con tiempo,
  ubicación y tipo de delito.
- **Indicador**: Resultado agregado por total, sector, tipo de delito, mes o hora.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Un usuario puede cargar y validar un CSV válido sin instrucciones técnicas
  adicionales en menos de 2 minutos.
- **SC-002**: El 100 % de las filas inválidas recibe un error identificable por número
  de fila y problema.
- **SC-003**: El dashboard muestra exactamente cinco gráficos correspondientes a los
  cinco KPI solicitados cuando existen datos.
- **SC-004**: Al repetir la integración de un mismo archivo válido, el total final de
  denuncias no aumenta por duplicación.
- **SC-005**: El sistema rechaza el 100 % de archivos sin alguna columna obligatoria,
  fechas fuera del formato requerido, horas fuera de 0 a 23 o campos obligatorios vacíos.
- **SC-006**: Ante datos inexistentes o una consulta fallida, el 100 % de los indicadores
  muestra un mensaje de error y nunca un reemplazo por datos ficticios.
- **SC-007**: Todos los mensajes visibles principales están en español y la interfaz
  identifica los datos como ficticios.

## Assumptions

- El usuario carga un CSV con codificación compatible con lectura de texto estándar.
- Existe una ubicación persistida disponible para staging y para el modelo analítico.
- Las columnas extra no invalidan por sí mismas un CSV si están presentes las obligatorias.
- Las categorías nuevas se incorporan cuando aparecen en los datos válidos.
- No se requiere autenticación, usuarios concurrentes ni perfiles de acceso.
- La aplicación se usa como proyecto personal de aprendizaje y no como servicio de producción.
- Las métricas se calculan a partir de los datos que ya fueron integrados.
