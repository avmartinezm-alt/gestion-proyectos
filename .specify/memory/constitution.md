<!--
Sync Impact Report:
- Version change: none -> 1.0.0
- Modified principles: none
- Added principles: propósito educativo y alcance, datos ficticios, stack aprobado,
  seguridad de credenciales, manejo explícito de datos faltantes, modularidad,
  idempotencia del ETL, interfaz y comentarios en español
- Added sections: Restricciones técnicas, Flujo de desarrollo
- Removed sections: none
- Follow-up TODOs: none
-->
# Datamart Denuncias SJL Constitution

## Core Principles

### I. Alcance educativo y personal
Este proyecto es personal y tiene como finalidad el aprendizaje. No se considera ni se
presenta como una solución preparada para producción. Las decisiones deben priorizar la
comprensión y el ejercicio práctico sin convertir requisitos de operación empresarial en
obligaciones implícitas.

### II. Datos exclusivamente ficticios
Todos los datos utilizados en carga, validación, staging, ETL, KPIs y visualización deben
ser ficticios. La interfaz debe indicar claramente que los datos mostrados son ficticios
antes de presentar cualquier panel o resultado.

### III. Seguridad de credenciales
Las credenciales, cadenas de conexión y otros secretos deben existir únicamente en un
archivo `.env` o mediante variables de entorno equivalentes. Está prohibido incluir
secretos en el código fuente, archivos versionados, ejemplos, capturas o registros
revisables del repositorio. El archivo `.env` debe permanecer excluido del control de
versiones.

### IV. Ausencia de datos visible y verificable
El dashboard no debe usar datos de respaldo, valores simulados ni resultados
precalculados para ocultar una falta de información. Cuando falte un dato, no pueda
cargarse o falle una validación, la interfaz debe mostrar un error explícito y comprensible
en español.

### V. Modularidad, idempotencia y comunicación en español
Carga, validación, staging, ETL, cálculo de KPIs y dashboard deben implementarse como
módulos separados con responsabilidades claras. El proceso ETL debe producir el mismo
resultado ante ejecuciones repetidas y no debe duplicar datos. Los comentarios del
código y los mensajes visibles de la interfaz deben redactarse en español.

## Restricciones técnicas
El proyecto debe utilizar Python 3, FastAPI, MySQL, pandas y SQLAlchemy con el controlador
`pymysql`. El dashboard debe implementarse con HTML y JavaScript y Chart.js. Las
tecnologías de estas dependencias no deben reemplazarse sin una modificación aprobada
de esta constitución.

## Flujo de desarrollo
Cada etapa funcional debe exponer entradas, transformaciones y errores de forma
independiente. Las validaciones deben ejecutarse antes de publicar datos en staging o en
tablas analíticas. Cada cambio debe preservar la ejecución repetible del ETL y comprobar
que no se generan duplicados ni se muestran valores falsos ante una falla.

## Governance
Esta constitución define las reglas obligatorias del proyecto. Toda modificación debe
documentar el cambio, actualizar la versión y conservar o justificar explícidamente las
excepciones. Las revisiones de código y las validaciones deben comprobar el cumplimiento
de las reglas anteriores, especialmente la protección de secretos, la separación de etapas,
la idempotencia del ETL y la presentación correcta de errores.

Los cambios de constitución siguen semántica SemVer: una nueva sección o principio
materialmente ampliado exige incremento MENOR; una eliminación o redefinición
incompatible exige incremento MAYOR; y una aclaración sin cambio de alcance exige
incremento de PARCHE.

**Version**: 1.0.0 | **Ratified**: 2026-11-28 | **Last Amended**: 2026-11-28
