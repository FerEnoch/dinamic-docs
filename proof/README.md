# Adjudicación · prueba estructural de borradores

Este script de Python 3 (solo biblioteca estándar) genera el caso ficticio fijo
`DEMO-ADJ-0001` sin red, credenciales, datos históricos ni LibreOffice. **No es un
motor de producción ni afirma paridad con v1.** No implementa interfaz ni decide
la tecnología de la aplicación futura.

## Dos corridas con las plantillas piloto y cotejo en Writer (T9)

Desde la raíz, con las cinco plantillas piloto **locales** y sin usar una carpeta
operativa, ejecutá:

```sh
salida=$(mktemp -d)
python3 -B proof/run_adjudicacion.py --output "$salida"
python3 -B proof/run_adjudicacion.py --output "$salida"
```

El catálogo por defecto es `plantillas-piloto.json` en la raíz del proyecto.
`--catalog /ruta/catalogo.json` permite usar un catálogo aislado: solo lee
`adjudicacion.{informe,resolucion,notificacion,appe}.local` y
`acta_consejo.local`. Las rutas relativas se resuelven desde el catálogo.

Esperá `revision-001/` y `revision-002/`, cada una con `informe.docx`,
`resolucion.docx`, `notificacion.docx` y `appe.docx`, más un único
`acta_consejo.docx` y un `historial.json` de un expediente en la raíz de salida.
En Writer, cotejá el membrete, la leyenda del año y la numeración con el modelo
actual, y el rótulo de borrador al final del cuerpo de la resolución. Verificá la
única entrada de lista del acta, el tratamiento singular, las uniones de las frases
y el documento ficticio de conformidad. Con las mismas plantillas, ni la primera
revisión ni el acta ni el historial cambian. La referencia autorizada es T3.

## Editar las plantillas en su carpeta

Abrí en Writer los `.docx` normales de las rutas `.local`. Podés editar el
membrete, la leyenda del año o los estilos y guardar en el mismo lugar. Los
`{MARCADORES}` son el contrato protegido: **no los renombres ni los borres**.
El acta debe conservar su parte de numeración vacía y enlazada; la definición de
lista se agrega solamente a la copia generada.

1. Si falla un marcador, reabrí en Writer la plantilla del rol indicado.
2. Restaurá el token exacto del modelo, con llaves y mayúsculas (p. ej. `{NUMERO_EXPTE}`).
3. Guardá como `.docx` y volvé a correr el comando con el mismo catálogo y salida.

La prueba valida los cinco roles antes de tocar la salida. Si una plantilla
falla, los cinco estados `ok`/`error` y la corrección sugerida salen por stderr,
y el comando termina con código 1. Se detectan archivos ausentes, extensiones
incorrectas, macros, relaciones externas, marcadores desconocidos y paquetes
ilegibles o inválidos. La validación no garantiza detectar un marcador borrado.

Para comprobar la evolución sin tocar los modelos originales, usá desde la
primera corrida un catálogo aislado con cinco copias locales. Tras dos corridas,
editá y guardá una copia (p. ej. el año de la resolución) y repetí el comando: se
crea `revision-003/` sin modificar las anteriores. La única entrada de
`historial.json` guarda `plantillas`, el SHA-256 de los bytes de los cinco `.docx`
concatenados en orden alfabético de rol, y `acta`, la huella para verificar el acta
previa. Se actualiza el historial cuando cambia la huella de plantillas, y el acta
única solo si cambian sus bytes. El registro no guarda rutas ni credenciales.

Corré secuencialmente en una carpeta descartable nueva (con padre existente),
vacía o de esta misma versión de la prueba. No uses `planilla/`, `form-RAI.json`
ni salidas históricas. Una falla de E/S podría dejar la salida incompleta; en ese
caso usá una nueva carpeta descartable. No se versionan plantillas, documentos
generados ni catálogos locales.

Tests de CLI con DOCX sintéticos aislados:
`python3 -B -m unittest discover -s proof -p 'test_*.py'`.
