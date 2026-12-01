# Adjudicación · prueba estructural de borradores

Este script de Python 3 (solo biblioteca estándar) genera el caso ficticio fijo
`DEMO-ADJ-0001` sin red, credenciales, datos históricos ni LibreOffice. **No es un
motor de producción ni afirma paridad con v1.** No implementa interfaz ni decide
la tecnología de la aplicación futura.

## Corridas con las plantillas piloto ODT y control en Writer (T20)

Por cada rol del catálogo, abrí el modelo en Writer y guardá una copia local
como **Texto ODF (`.odt`)**. Actualizá las cinco rutas `.local` para apuntar a esas
copias. No se admite `.docx`, ni basta con cambiar la extensión. Desde la raíz,
con el catálogo ya actualizado y sin usar una carpeta operativa, ejecutá:

```sh
salida=$(mktemp -d)
python3 -B proof/run_adjudicacion.py --output "$salida"
python3 -B proof/run_adjudicacion.py --output "$salida"
```

El catálogo por defecto es `plantillas-piloto.json` en la raíz del proyecto.
`--catalog /ruta/catalogo.json` permite usar un catálogo aislado: solo lee
`adjudicacion.{informe,resolucion,notificacion,appe}.local` y
`acta_consejo.local`. Las rutas relativas se resuelven desde el catálogo.

Esperá `revision-001/` y `revision-002/`, cada una con `informe.odt`,
`resolucion.odt`, `notificacion.odt` y `appe.odt`, más un único
`acta_consejo.odt` y un `historial.json` de un expediente en la raíz de salida.
En Writer, cotejá el encabezado, el pie, la leyenda del año y la numeración con
el modelo convertido. El rótulo de borrador va en su propio párrafo al final del
cuerpo, fuera del membrete. En la resolución, corregí en Writer cualquier lista
estática no deseada después de «Por ello:» en la plantilla; la prueba conserva la
estructura de esa sección. Verificá una única entrada nueva en la lista
numerada del acta: `Expte:`, una tabulación y el expediente seguido de `(NI):`.
El párrafo sigue la estructura del modelo facilitado por el usuario:
regularización, lote y manzana, vecinal, plano de `{PLANO_OBJ}` Nº `{PLANO_NUM}`,
consejo de adjudicar a la ocupante, escritura tras cancelar el precio y
continuidad del programa con su ordenanza, cerrando con `.-`. En singular el
nombre va como se carga en el formulario, con tratamiento en minúscula y sin coma
(por ejemplo, `sra. Apellido Nombres, D.N.I. N° ...`); en plural cada persona
lleva tratamiento en mayúscula, apellido paterno en mayúsculas, coma antes del
nombre y coma después de cada DNI salvo el último, unidas por `, y `. El acta no
lleva apellido materno. Los datos son
ficticios. Con las mismas plantillas y opciones, las revisiones son idénticas
entre sí y el acta y el historial conservan sus bytes. Usá una salida nueva para
cada control. El cotejo con la referencia autorizada requiere el OK directo del usuario (T3).

La corrida base usa una adjudicataria e incluye el croquis y la conformidad.
`--sin-croquis` omite solo la cláusula del croquis; `--sin-conformidad` quita el
párrafo entero de conformidad. `--genero {femenino,masculino,mixto}` elige el juego
ficticio y `--plural` usa dos adjudicatarios, con concordancia en los borradores
y en el acta. `mixto` requiere `--plural` y genera un hombre y una mujer ficticios;
sin `--plural` se rechaza con código 2 antes de modificar la salida. Usá una
salida descartable diferente para cada combinación y no reutilices salidas
anteriores al cotejo con las referencias aprobadas.

```sh
variantes=$(mktemp -d)
python3 -B proof/run_adjudicacion.py --output "$variantes/sin-croquis" --sin-croquis
python3 -B proof/run_adjudicacion.py --output "$variantes/sin-conformidad" --sin-conformidad
python3 -B proof/run_adjudicacion.py --output "$variantes/masculino" --genero masculino
python3 -B proof/run_adjudicacion.py --output "$variantes/plural" --plural
python3 -B proof/run_adjudicacion.py --output "$variantes/masculino-plural" --genero masculino --plural
python3 -B proof/run_adjudicacion.py --output "$variantes/mixto" --genero mixto --plural
```

Para T22 (`masculino` y `plural`) y T24 (`masculino-plural`), ejecutá dos veces
cada comando con su misma salida. En Writer, controlá «del Sr.» en masculino
singular y plural, sin «de el» en los borradores, incluida la conformidad.
Verificá el apellido materno de cada persona en plural: como dato personal en
el informe, la resolución y APPE. Cada salida debe conservar la primera revisión,
una única entrada
y rótulo en el acta y un solo registro de historial.

Los borradores muestran el expediente con `(NI)`, una carátula común con datos
ficticios, personas como `APELLIDO, Nombre` y el saludo completo en notificación.
En el par mixto se usa el plural masculino para el grupo y el tratamiento y estado
civil correspondientes a cada persona.

Para Escrituración usá `--tramite escrituracion`: genera informe, resolución y
APPE con el caso `DEMO-ESC-0001`, sin notificación ni acta, y el historial guarda
solo las plantillas. `--personas {1,2,3}` fija la cantidad de adjudicatarios
(`--plural` equivale a 2 y no se combina con otro valor; `mixto` exige
exactamente dos y se rechaza con código 2). La carátula usa `Mz.` sin nómina, el
antecedente dice que el lote se encuentra adjudicado mediante resolución
ficticia y el titular lleva el prefijo de la v1 (`del adjudicatario, `, `de la
adjudicataria, `, `de los adjudicatarios, `, `de las adjudicatarias, `). Con tres
personas la unión es `A, B y C` en nombres y `A, B, y C` en el acta. El caso de
sucesión con párrafos ad hoc de las referencias queda fuera del sintético: se
coteja la forma estándar (singular y plural de 2) y el acuerdo triple del APPE.
El antecedente cita a la titular anterior sintética y el pago figura cancelado;
`--sin-pago` omite solo la mención de cancelación.

El domicilio no es un dato del formulario y no debe aparecer en ningún documento,
incluidos el informe y la resolución. Los datos personales llevan nombre, DNI,
CUIL, apellido materno si existe y estado civil donde los pide el marcador.
En APPE se quita de la copia la lista numerada vacía inicial que mostraba un «1»;
no se reordenan los párrafos del modelo.

## Editar las plantillas en su carpeta

Abrí en Writer los `.odt` de las rutas `.local`. Podés editar el membrete, la
leyenda del año o los estilos y guardar en el mismo lugar. Los `{MARCADORES}`
son el contrato protegido: **no los renombres ni los borres**. Writer puede
aplicar distintos estilos dentro de un marcador, pero sus caracteres deben estar
juntos en un mismo párrafo, sin espacios, tabulaciones ni saltos intercalados.
La entrada de lista del acta se agrega solamente a la copia generada.

1. Si falla un marcador, reabrí en Writer la plantilla del rol indicado.
2. Restaurá el token exacto del modelo, con llaves y mayúsculas (p. ej. `{NUMERO_EXPTE}`).
3. Guardá como `.odt` y volvé a correr el comando con el mismo catálogo y salida.

La prueba valida los cinco roles antes de tocar la salida. Si una plantilla
falla, los cinco estados `ok`/`error` y la corrección sugerida salen por stderr,
y el comando termina con código 1 sin crear ni modificar la salida. Se detectan
archivos ausentes, extensiones incorrectas (con un aviso específico para `.docx`),
macros o scripts, vínculos externos, marcadores desconocidos y paquetes ODT de
texto ilegibles o inválidos. También se rechaza una mención de «domicilio» en el
contenido o los estilos del borrador. El error indica el rol, la parte XML y,
cuando corresponde, el número de párrafo o encabezado en esa parte (desde 1).
Quitá el texto fijo en Writer antes de volver a correr la prueba. La validación
no garantiza detectar un marcador borrado.

Para comprobar la evolución sin tocar los modelos originales, usá desde la
primera corrida un catálogo aislado con cinco copias locales. Tras dos corridas,
editá y guardá una copia (p. ej. el año de la resolución) y repetí el comando: se
crea `revision-003/` sin modificar las anteriores. La única entrada de
`historial.json` guarda `plantillas`, el SHA-256 de los bytes de los cinco `.odt`
concatenados en orden alfabético de rol, y `acta`, la huella para verificar el acta
previa. Se actualiza el historial cuando cambia la huella de plantillas, y el acta
única solo si cambian sus bytes. El registro no guarda rutas ni credenciales.

Corré secuencialmente en una carpeta descartable nueva (con padre existente),
vacía o de esta misma versión de la prueba. No uses `planilla/`, `form-RAI.json`
ni salidas históricas. Una falla de E/S podría dejar la salida incompleta; en ese
caso usá una nueva carpeta descartable. No se versionan plantillas, documentos
generados ni catálogos locales.

Tests de CLI con ODT sintéticos aislados:
`python3 -B -m unittest discover -s proof -p 'test_*.py'`.
