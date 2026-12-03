# Dinamic Docs · shell local (T1 + T2)

App de escritorio Tauri (Windows y Linux) que genera los borradores de un
expediente con el motor validado de `proof/`. Sin red, sin PDF, sin hoja de
cálculo. Versión de producción: el formulario acepta datos reales y no muestra
advertencias; los datos viven solo en el equipo del operador.

## Requisitos

Rust + Cargo, Tauri CLI 2 (`cargo tauri`), dependencias de compilación de
Tauri para la plataforma, Python 3 (`python3` en Linux, `python` en Windows) y
LibreOffice Writer en PATH (`libreoffice` / `soffice.exe`). El bundle incluye
el motor y el paquete Python de la app (`engine/`), no Python ni LibreOffice.

## Ejecución

Desde `app/`:

```sh
cargo tauri dev
```

1. Elegí el trámite (Adjudicación o Escrituración).
2. Completá el formulario. Los grupos, etiquetas, obligatorios y reglas de
   disponibilidad provienen de `app/form_schema.py` (única fuente de verdad,
   expuesta a la UI vía `schema_json.py`): obligatorios B, C, M, U, V, W y AP;
   AD/AE/AF se habilitan solo si AC es «Sí»; J, K, AQ y AR no aplican.
   «Guardar borrador» escribe un JSON local; «Abrir borrador» lo recupera.
3. «Generar expediente» pide el catálogo (`plantillas-piloto.json`), la carpeta
   de salida y escribe la revisión con los ODT del trámite. Si falta una
   plantilla o un dato obligatorio, informa el error y no genera a medias.
4. «Abrir carpeta» y «Abrir en Writer» operan sobre lo generado.

## Módulos Python

- `form_schema.py`: contrato del formulario (columnas v1 B–AS, grupos, reglas).
- `adapter.py`: columnas → los 48 marcadores del motor. Paridad probada contra
  el fixture validado; dos diferencias legítimas y documentadas: la cláusula
  del grupo familiar no dice «ficticio», y la carátula es la columna C tal cual
  la carga el operador (el fixture la derivaba).
- `draft.py`: guardar/reabrir el borrador como JSON local.
- `generate.py`: orquesta el motor real (`render`, `next_revision`,
  `history_record`) con los valores del formulario. El historial se clavea por
  el expediente completo que tipeó el operador (con su sufijo `(NI)`/`(VS)`);
  una carpeta del CLI sintético y una de la app no se mezclan.

## Regeneración y acta

Cada expediente vive en su propia carpeta de salida. Generar dos veces con los
mismos datos crea `revision-002` con documentos idénticos, sin duplicar la
entrada del acta ni el registro histórico. Si corregís un dato que NO cambia el
entrada del acta (por ejemplo, el avalúo), regenerás en la misma carpeta. Si
cambiás datos de las personas (aparecen en el acta), la carpeta se rechaza
intacta: usá una carpeta nueva para esa versión del expediente.

## Tests

Desde la raíz del repositorio (solo biblioteca estándar):

```sh
python3 -B -m unittest discover -s app/tests -p 'test_*.py'
```

- `test_adapter.py`: paridad contra el fixture del motor (singular, plural y
  escrituración), validación de obligatorios/reglas, roundtrip del borrador y
  diferencial completo contra el CLI: `generate.py` reproduce la salida del
  motor cláusula por cláusula, con la única salvedad de la cláusula del grupo
  familiar y del rótulo de borrador.
- `test_bridge.py`: el puente T1 fijo sigue siendo byte-idéntico al CLI.
- `proof/test_adjudicacion.py`: 24 tests del motor, sin cambios.

Nota: el `estado` dentro de `historial.json` conserva el rótulo sintético del
motor («BORRADOR SINTÉTICO») por compatibilidad con `next_revision`; es un
archivo interno, no contenido de los documentos. Pendiente para una tarea del
motor.
