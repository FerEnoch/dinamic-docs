# RD · Documentos dinámicos — Piloto para Windows

**Estado: borrador para validar con el equipo.** Una persona operadora carga un expediente de **Adjudicación** o **Escrituración** y obtiene los borradores correspondientes para revisar y editar en **LibreOffice**, sin depender de Google, de la nube ni de una conexión a internet. La aplicación es de uso interno; no aprueba ni firma documentos.

## Qué queremos validar

- Que el equipo pueda pasar del formulario al juego completo de documentos sin copiar los mismos datos en cada plantilla.
- Que el texto administrativo, las variantes de redacción y el formato sean usables en LibreOffice en Windows.
- Que el trabajo de un expediente pueda retomarse y regenerarse sin perder borradores ni duplicar su entrada en el acta.

## Recorrido del piloto

1. **Elegir el trámite.** La app indica qué se va a generar y si se actualizan el acta del responsable y su registro histórico.
2. **Cargar los datos.** Formulario con secciones de expediente, antecedentes, inmueble, personas y responsable. Las preguntas se basan en la primera fila de la planilla y el mapeo de la v1; las reglas y la obligatoriedad se confirman por trámite. El borrador se guarda en el equipo, sin enviarse a ningún servicio.
3. **Revisar antes de generar.** Ver los datos clave, los documentos previstos y la carpeta de destino. Si falta un dato requerido o una plantilla no es válida, mostrar el problema y cómo corregirlo sin perder lo cargado.
4. **Generar y revisar en LibreOffice.** Mostrar qué se guardó, dónde y qué registro histórico se creó. Permitir abrir la carpeta y los documentos en Writer. Los archivos son borradores hasta su revisión por el equipo.

### Salidas esperadas

| Trámite | Archivos del expediente | Registro por responsable |
| --- | --- | --- |
| Adjudicación | Informe, resolución, notificación y APPE | Una entrada en el Acta de Consejo y un registro histórico local. |
| Escrituración | Informe, resolución y APPE | Guarda el registro histórico local; no agrega entrada al acta ni genera notificación. |

**Paridad con la v1** significa preservar el texto, los documentos y el resultado administrativo para estos dos trámites. No significa replicar las columnas fijas, los IDs de Drive ni el borrado de párrafos por número de posición.

## Alcance y límites

| Dentro del piloto | Después del piloto |
| --- | --- |
| App de escritorio Tauri en Windows, generación local y borradores recuperables. | Otros trámites, importación masiva del historial y editor de plantillas dentro de la app. |
| Plantillas existentes `.docx`, versionadas con la app. Salidas `.docx` verificadas en LibreOffice Writer. Sin hoja de cálculo: el registro histórico es local. | Evaluar `.odt`/`.ods` como formatos nativos cuando no haga falta conservar los existentes. |
| Destino local visible; revisión, edición y aprobación fuera del generador. Un responsable mantiene su acta local, sin edición simultánea entre equipos. | Carpeta **Compartidos**: publicar deliberadamente un paquete y recuperarlo desde otro equipo autorizado. Luego evaluar una web interna de consulta. |

La primera fila del XLSX es una referencia de preguntas, no una base de datos de producción para la app nueva. No se importa el formulario de Google ni se incluyen expedientes históricos en el prototipo o en pruebas.

## Criterios de aceptación propuestos

- **Sin red en Windows:** una persona puede cargar, cerrar, reabrir y completar un expediente por cada trámite. Generar no requiere cuentas de Google ni conexión.
- **Documentos correctos:** la matriz de salidas se cumple. Se prueban casos sintéticos de uno y varios beneficiarios, variantes de redacción y cláusulas que aplican o no. No quedan marcadores sin resolver; se conservan encabezados, tablas, listas y formato relevante en Writer. Se compara contenido y presentación contra un juego de referencia autorizado, no los bytes del archivo.
- **Errores recuperables:** con una plantilla faltante, un dato inválido o un destino no escribible, se informa la causa, se conserva el borrador y no se registra una generación completa ni un registro huérfano.
- **Regeneración segura:** queda una nueva revisión en lugar de sobrescribir archivos que alguien pudo editar. El acta y el registro histórico no duplican la misma entrada si se reintenta o corrige la generación.
- **Revisión operativa:** dos personas del equipo completan ambos trámites de prueba y abren las salidas en LibreOffice. Anotamos tiempos y correcciones manuales; no se considera validado el piloto si hay errores de contenido o formato que impidan la revisión.

## Decisiones de implementación a validar

1. **Primero, riesgo de plantillas.** Auditar marcadores reales de los dos juegos `.docx` —incluidos los partidos en fragmentos de formato— y reglas de cláusulas condicionales contra `script-v1/textReplacer.gs`. Probar una Adjudicación completa en Writer antes de implementar toda la interfaz.
2. **Separar formulario, reglas y archivos.** Usar claves de campo estables y un catálogo trámite → documentos. Asociar cada generación a una revisión del expediente y de las plantillas. El almacenamiento y la apertura de archivos quedan detrás de una capa local; la interfaz no depende directamente de ella.
3. **Cuidar los datos personales.** No incluir expedientes reales en código, pruebas, telemetría ni prototipos. Validar con el equipo dónde se guardan y cómo se respaldan o eliminan los archivos locales antes de usar datos reales.
4. **Compartir no es editar en simultáneo.** R2 es candidato para guardar paquetes publicados, no un sistema de archivos ni la autoridad de permisos. Si se incorpora, usar depósito privado, autenticación institucional y autorización por expediente o equipo; conservar revisiones sin sobrescrituras silenciosas. Confirmar política de almacenamiento y retención antes de subir datos reales.

## Referencias y siguiente paso

- [Generación y matriz heredada](../script-v1/inicProcAdministrativo.gs) · [Entrada de la v1](../script-v1/generarDocsRD.gs) · [Reglas de texto](../script-v1/textReplacer.gs)
- [Prototipo navegable](../design/windows-pilot/01-expediente.html) — simula el recorrido y sus salidas; no genera archivos ni guarda datos.
- Validar el recorrido con operadores y revisar las plantillas de ambos trámites. Después, implementar una primera Adjudicación de punta a punta, incluyendo su acta y registro histórico; incorporar Escrituración para validar la segunda variante del mismo motor.
