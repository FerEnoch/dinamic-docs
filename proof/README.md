# Adjudicación · prueba estructural de borradores

Este script de Python 3 (solo biblioteca estándar) genera el caso ficticio fijo
`DEMO-ADJ-0001` sin red, credenciales, datos históricos ni LibreOffice. **No es un
motor de producción ni afirma paridad con v1.** No implementa interfaz ni decide
la tecnología de la aplicación futura.

## Dos corridas con las plantillas piloto y cotejo en Writer (T5)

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
En T5, abrí en Writer los borradores y el acta. Verificá la única entrada de
lista del acta (expediente, antecedentes, inmueble y adjudicataria), el tratamiento
singular, las uniones de las frases y el documento ficticio de conformidad en el
informe y la resolución. En la resolución, revisá el membrete sin cambios,
la leyenda del año encima del número y el rótulo de borrador al final del cuerpo.
Verificá que ni la primera revisión ni el acta ni el registro cambien al repetir la
corrida. La comparación con una referencia autorizada es T3.

Solo para corridas secuenciales: usá una carpeta nueva (con el padre existente),
vacía o de esta misma versión de la prueba, con el catálogo sin cambios. No uses
entradas ni salidas históricas. El modelo de acta debe tener su parte de numeración
vacía ya enlazada: solo en la copia del acta se incorpora la definición de lista.
Se rechazan macros, relaciones externas y marcadores desconocidos antes de escribir.
Una falla de E/S
podría dejar una salida incompleta; en tal caso usá una nueva carpeta descartable.
No se versionan plantillas, documentos generados ni catálogos locales.

Tests de CLI con DOCX sintéticos aislados:
`python3 -B -m unittest discover -s proof -p 'test_*.py'`.
